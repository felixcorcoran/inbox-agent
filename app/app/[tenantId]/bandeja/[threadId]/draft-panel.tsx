"use client";

import { useState } from "react";

import { Button, Notice } from "@/components/ui";
import { ApiProblem } from "@/lib/api/client";
import { explain } from "@/lib/api/messages";
import {
  useAgentRun,
  useApproveDraft,
  useRegenerateDraft,
  useRejectDraft,
  type Draft,
} from "@/lib/api/queries";

const TOOL_LABEL: Record<string, string> = {
  list_services: "Consultó los servicios",
  check_availability: "Consultó los huecos libres",
  propose_booking: "Comprobó una cita",
  search_knowledge: "Buscó en tus notas",
  submit_draft: "Escribió la respuesta",
};

/**
 * The assistant's draft: read, edit, approve, reject or ask for another one.
 * Nothing reaches the customer, and nothing is booked, until "Aprobar".
 */
export function DraftPanel({
  tenantId,
  threadId,
  draft,
  version,
  timeZone,
}: {
  tenantId: string;
  threadId: string;
  draft: Draft;
  version: number;
  timeZone: string;
}) {
  const approve = useApproveDraft(tenantId, threadId);
  const reject = useRejectDraft(tenantId, threadId);
  const regenerate = useRegenerateDraft(tenantId, threadId);
  const [text, setText] = useState(draft.body);
  const [showWhy, setShowWhy] = useState(false);
  const busy = approve.isPending || reject.isPending || regenerate.isPending;
  const failed = approve.error ?? reject.error ?? regenerate.error;

  const when = new Intl.DateTimeFormat("es-ES", {
    timeZone,
    weekday: "long",
    day: "numeric",
    month: "long",
    hour: "2-digit",
    minute: "2-digit",
  });

  return (
    <section
      aria-labelledby="draft-title"
      className="flex flex-col gap-3 rounded-lg border-2 border-foreground p-4"
    >
      <h2 id="draft-title" className="font-semibold">
        Respuesta preparada por el asistente
      </h2>

      {draft.needs_human_reason && (
        <Notice>
          <strong>Revísala antes de enviarla.</strong>{" "}
          {draft.needs_human_reason}
        </Notice>
      )}

      <label htmlFor="draft-text" className="sr-only">
        Texto de la respuesta
      </label>
      <textarea
        id="draft-text"
        value={text}
        onChange={(e) => setText(e.target.value)}
        maxLength={4000}
        rows={5}
        className="rounded-lg border border-line bg-background px-3 py-2 text-base outline-none focus:border-foreground"
      />

      {draft.proposed_actions.length > 0 && (
        <div className="flex flex-col gap-1">
          <h3 className="text-sm font-semibold">Al aprobar, se reservará:</h3>
          <ul className="text-sm">
            {draft.proposed_actions.map((action) => (
              <li key={action.start + action.resource_id}>
                {action.service} con {action.resource},{" "}
                <span className="first-letter:uppercase">
                  {when.format(new Date(action.start))}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {draft.citations.length > 0 && (
        <div className="flex flex-col gap-1">
          <h3 className="text-sm font-semibold">Sacado de tus notas:</h3>
          <ul className="flex flex-col gap-1 text-sm text-muted">
            {draft.citations.map((citation) => (
              <li key={citation.chunk_id + citation.quote}>
                <q>{citation.quote}</q>
              </li>
            ))}
          </ul>
        </div>
      )}

      {failed && (
        <Notice tone="error">
          {failed instanceof ApiProblem && failed.type === "slot-taken"
            ? "Esa hora ya no está libre. Pide otra respuesta o edítala y responde a mano."
            : explain(failed)}
        </Notice>
      )}

      <div className="flex flex-wrap gap-3">
        <Button
          disabled={busy || !text.trim()}
          onClick={() =>
            approve.mutate({
              draftId: draft.id,
              expected_version: version,
              body: text.trim() === draft.body ? null : text.trim(),
            })
          }
        >
          {approve.isPending
            ? "Enviando…"
            : draft.proposed_actions.length > 0
              ? "Aprobar, enviar y reservar"
              : "Aprobar y enviar"}
        </Button>
        <Button
          variant="secondary"
          disabled={busy}
          onClick={() => regenerate.mutate()}
        >
          Otra respuesta
        </Button>
        <Button
          variant="danger"
          disabled={busy}
          onClick={() => reject.mutate(draft.id)}
        >
          Descartar
        </Button>
        <button
          type="button"
          aria-expanded={showWhy}
          onClick={() => setShowWhy(!showWhy)}
          className="min-h-11 text-sm underline"
        >
          ¿Por qué?
        </button>
      </div>

      {showWhy && <Why tenantId={tenantId} runId={draft.run_id} />}
    </section>
  );
}

const seconds = new Intl.NumberFormat("es-ES", { maximumFractionDigits: 1 });
const tokens = new Intl.NumberFormat("es-ES");

function Why({ tenantId, runId }: { tenantId: string; runId: string }) {
  const run = useAgentRun(tenantId, runId);
  if (run.isPending) return <p className="text-sm text-muted">Cargando…</p>;
  if (!run.data) return null;
  const steps = run.data.steps as { tool?: string; arguments?: unknown }[];
  return (
    <div className="flex flex-col gap-2 rounded-lg bg-surface p-3 text-sm">
      <ol className="flex list-decimal flex-col gap-1 pl-5">
        {steps.map((step, index) => (
          <li key={index}>
            {step.tool
              ? (TOOL_LABEL[step.tool] ?? step.tool)
              : "Respondió sin herramientas"}
            {step.tool === "search_knowledge" &&
              typeof step.arguments === "object" &&
              step.arguments !== null &&
              "query" in step.arguments && (
                <>: «{String(step.arguments.query)}»</>
              )}
          </li>
        ))}
      </ol>
      <p className="text-muted">
        {run.data.model} · {seconds.format((run.data.latency_ms ?? 0) / 1000)} s
        ·{" "}
        {tokens.format(
          (run.data.prompt_tokens ?? 0) + (run.data.completion_tokens ?? 0),
        )}{" "}
        tokens
      </p>
    </div>
  );
}
