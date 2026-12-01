"use client";

import { useState } from "react";

import { Button, Notice } from "@/components/ui";
import { ApiProblem } from "@/lib/api/client";
import { useExplain } from "@/lib/api/messages";
import {
  useAgentRun,
  useApproveDraft,
  useRegenerateDraft,
  useRejectDraft,
  type Draft,
} from "@/lib/api/queries";
import { useCopy, useFormat } from "@/lib/i18n/client";
import { defineCopy } from "@/lib/i18n/locale";

const copy = defineCopy({
  es: {
    tools: {
      list_services: "Consultó los servicios",
      check_availability: "Consultó los huecos libres",
      propose_booking: "Comprobó una cita",
      search_knowledge: "Buscó en tus notas",
      submit_draft: "Escribió la respuesta",
    } as Record<string, string>,
    noTools: "Respondió sin herramientas",
    title: "Respuesta preparada por el asistente",
    review: "Revísala antes de enviarla.",
    text: "Texto de la respuesta",
    willBook: "Al aprobar, se reservará:",
    booking: (service: string, resource: string) =>
      `${service} con ${resource}, `,
    fromNotes: "Sacado de tus notas:",
    slotTaken:
      "Esa hora ya no está libre. Pide otra respuesta o edítala y responde a mano.",
    sending: "Enviando…",
    approveAndBook: "Aprobar, enviar y reservar",
    approve: "Aprobar y enviar",
    another: "Otra respuesta",
    discard: "Descartar",
    why: "¿Por qué?",
    loading: "Cargando…",
  },
  en: {
    tools: {
      list_services: "Looked up the services",
      check_availability: "Looked up the free slots",
      propose_booking: "Checked an appointment",
      search_knowledge: "Searched your notes",
      submit_draft: "Wrote the reply",
    } as Record<string, string>,
    noTools: "Replied without tools",
    title: "Reply drafted by the assistant",
    review: "Review it before sending it.",
    text: "Reply text",
    willBook: "On approval, this will be booked:",
    booking: (service: string, resource: string) =>
      `${service} with ${resource}, `,
    fromNotes: "Taken from your notes:",
    slotTaken:
      "That time is no longer free. Ask for another reply, or edit it and answer yourself.",
    sending: "Sending…",
    approveAndBook: "Approve, send and book",
    approve: "Approve and send",
    another: "Another reply",
    discard: "Discard",
    why: "Why?",
    loading: "Loading…",
  },
});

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
  const t = useCopy(copy);
  const { tag } = useFormat();
  const explain = useExplain();
  const [text, setText] = useState(draft.body);
  const [showWhy, setShowWhy] = useState(false);
  const busy = approve.isPending || reject.isPending || regenerate.isPending;
  const failed = approve.error ?? reject.error ?? regenerate.error;

  const when = new Intl.DateTimeFormat(tag, {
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
      className="flex flex-col gap-3 rounded-2xl border border-line border-t-4 border-t-mark bg-background p-4 sm:p-5"
    >
      <h2 id="draft-title" className="text-xl">
        <span className="highlight">{t.title}</span>
      </h2>

      {draft.needs_human_reason && (
        <Notice>
          <strong>{t.review}</strong> {draft.needs_human_reason}
        </Notice>
      )}

      <label htmlFor="draft-text" className="sr-only">
        {t.text}
      </label>
      <textarea
        id="draft-text"
        value={text}
        onChange={(e) => setText(e.target.value)}
        maxLength={4000}
        rows={5}
        className="rounded-lg border border-line bg-mark/10 px-3 py-2 dark:bg-surface text-base outline-none focus:border-accent"
      />

      {draft.proposed_actions.length > 0 && (
        <div className="flex flex-col gap-1">
          <h3 className="text-sm font-semibold">{t.willBook}</h3>
          <ul className="text-sm">
            {draft.proposed_actions.map((action) => (
              <li key={action.start + action.resource_id}>
                {t.booking(action.service, action.resource)}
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
          <h3 className="text-sm font-semibold">{t.fromNotes}</h3>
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
            ? t.slotTaken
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
            ? t.sending
            : draft.proposed_actions.length > 0
              ? t.approveAndBook
              : t.approve}
        </Button>
        <Button
          variant="secondary"
          disabled={busy}
          onClick={() => regenerate.mutate()}
        >
          {t.another}
        </Button>
        <Button
          variant="danger"
          disabled={busy}
          onClick={() => reject.mutate(draft.id)}
        >
          {t.discard}
        </Button>
        <button
          type="button"
          aria-expanded={showWhy}
          onClick={() => setShowWhy(!showWhy)}
          className="min-h-11 text-sm link"
        >
          {t.why}
        </button>
      </div>

      {showWhy && <Why tenantId={tenantId} runId={draft.run_id} />}
    </section>
  );
}

function Why({ tenantId, runId }: { tenantId: string; runId: string }) {
  const run = useAgentRun(tenantId, runId);
  const t = useCopy(copy);
  const { tag } = useFormat();
  const seconds = new Intl.NumberFormat(tag, { maximumFractionDigits: 1 });
  const tokens = new Intl.NumberFormat(tag);
  if (run.isPending) return <p className="text-sm text-muted">{t.loading}</p>;
  if (!run.data) return null;
  const steps = run.data.steps as { tool?: string; arguments?: unknown }[];
  return (
    <div className="flex flex-col gap-2 rounded-lg bg-surface p-3 text-sm">
      <ol className="flex list-decimal flex-col gap-1 pl-5">
        {steps.map((step, index) => (
          <li key={index}>
            {step.tool ? (t.tools[step.tool] ?? step.tool) : t.noTools}
            {step.tool === "search_knowledge" &&
              typeof step.arguments === "object" &&
              step.arguments !== null &&
              "query" in step.arguments && (
                <>: “{String(step.arguments.query)}”</>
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
