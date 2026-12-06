"use client";

import { useQuery } from "@tanstack/react-query";
import { useParams } from "next/navigation";

import { useTenantTitle } from "@/components/document-title";
import { Notice } from "@/components/ui";
import { api, call } from "@/lib/api/client";
import { useExplain } from "@/lib/api/messages";
import { useCopy } from "@/lib/i18n/client";
import { defineCopy } from "@/lib/i18n/locale";

const copy = defineCopy({
  es: {
    loading: "Cargando…",
    title: "Uso del asistente",
    today: "Hoy",
    prepared: (done: number, limit: number) =>
      `${done} de ${limit} respuestas preparadas.`,
    meter: "Respuestas preparadas hoy",
    atLimit:
      "Al llegar al límite, los mensajes siguen llegando y el equipo responde a mano hasta mañana.",
    month: "Últimos 30 días",
    byAssistant: "Enviadas por el asistente",
    approved: "Aprobadas tal cual",
    edited: "Editadas antes de enviar",
    rejected: "Descartadas",
    review: "Marcadas para revisar",
    noneYet: "Aún no se ha decidido ninguna respuesta.",
    median: (minutes: number) =>
      `Se tarda una media de ${minutes} minutos en aprobar o descartar una respuesta.`,
    better:
      "Cuantas menos haya que editar, mejor está funcionando el asistente.",
  },
  en: {
    loading: "Loading…",
    title: "Assistant usage",
    today: "Today",
    prepared: (done: number, limit: number) =>
      `${done} of ${limit} replies drafted.`,
    meter: "Replies drafted today",
    atLimit:
      "At the limit, messages keep arriving and the team answers by hand until tomorrow.",
    month: "Last 30 days",
    byAssistant: "Sent by the assistant",
    approved: "Approved as drafted",
    edited: "Edited before sending",
    rejected: "Discarded",
    review: "Flagged for review",
    noneYet: "No reply has been decided yet.",
    median: (minutes: number) =>
      `It takes ${minutes} minutes on average to approve or discard a reply.`,
    better: "The fewer that need editing, the better the assistant is working.",
  },
});

export default function UsagePage() {
  const { tenantId } = useParams<{ tenantId: string }>();
  const t = useCopy(copy);
  useTenantTitle(t.title);
  const explain = useExplain();
  const usage = useQuery({
    queryKey: ["tenant", tenantId, "usage"],
    queryFn: () =>
      call(
        api.GET("/api/v1/tenants/{tenant_id}/usage", {
          params: { path: { tenant_id: tenantId } },
        }),
      ),
  });

  if (usage.isError)
    return <Notice tone="error">{explain(usage.error)}</Notice>;
  if (!usage.data) return <p className="text-muted">{t.loading}</p>;

  const u = usage.data;
  const decided =
    u.drafts_sent_by_assistant +
    u.drafts_approved +
    u.drafts_edited +
    u.drafts_rejected;
  const percent = (n: number) =>
    decided ? `${Math.round((n / decided) * 100)} %` : "—";

  return (
    <>
      <h1 className="text-3xl">{t.title}</h1>

      <section aria-labelledby="today" className="flex flex-col gap-2">
        <h2 id="today" className="font-semibold">
          {t.today}
        </h2>
        <p>{t.prepared(u.runs_today, u.runs_limit)}</p>
        <div
          role="meter"
          aria-label={t.meter}
          aria-valuemin={0}
          aria-valuemax={u.runs_limit}
          aria-valuenow={u.runs_today}
          className="h-2 w-full overflow-hidden rounded-full bg-surface"
        >
          <div
            className="h-full bg-accent"
            style={{
              width: `${Math.min(100, (u.runs_today / Math.max(1, u.runs_limit)) * 100)}%`,
            }}
          />
        </div>
        <p className="text-sm text-muted">{t.atLimit}</p>
      </section>

      <section aria-labelledby="month" className="flex flex-col gap-3">
        <h2 id="month" className="font-semibold">
          {t.month}
        </h2>
        <dl className="grid grid-cols-2 gap-3 sm:grid-cols-5">
          {[
            [
              t.byAssistant,
              u.drafts_sent_by_assistant,
              percent(u.drafts_sent_by_assistant),
            ],
            [t.approved, u.drafts_approved, percent(u.drafts_approved)],
            [t.edited, u.drafts_edited, percent(u.drafts_edited)],
            [t.rejected, u.drafts_rejected, percent(u.drafts_rejected)],
            [t.review, u.drafts_needing_review, null],
          ].map(([label, value, share]) => (
            <div
              key={String(label)}
              className="rounded-lg border border-line p-3"
            >
              <dt className="text-sm text-muted">{label}</dt>
              <dd className="text-2xl font-semibold tabular-nums">{value}</dd>
              {share && <dd className="text-sm text-muted">{share}</dd>}
            </div>
          ))}
        </dl>
        <p className="text-sm text-muted">
          {u.median_minutes_to_decision === null
            ? t.noneYet
            : t.median(u.median_minutes_to_decision)}{" "}
          {t.better}
        </p>
      </section>
    </>
  );
}
