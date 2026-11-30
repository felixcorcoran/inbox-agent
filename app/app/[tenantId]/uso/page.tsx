"use client";

import { useQuery } from "@tanstack/react-query";
import { useParams } from "next/navigation";

import { Notice } from "@/components/ui";
import { api, call } from "@/lib/api/client";
import { explain } from "@/lib/api/messages";

export default function UsagePage() {
  const { tenantId } = useParams<{ tenantId: string }>();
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
  if (!usage.data) return <p className="text-muted">Cargando…</p>;

  const u = usage.data;
  const decided = u.drafts_approved + u.drafts_edited + u.drafts_rejected;
  const percent = (n: number) =>
    decided ? `${Math.round((n / decided) * 100)} %` : "—";

  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight">
        Uso del asistente
      </h1>

      <section aria-labelledby="today" className="flex flex-col gap-2">
        <h2 id="today" className="font-semibold">
          Hoy
        </h2>
        <p>
          {u.runs_today} de {u.runs_limit} respuestas preparadas.
        </p>
        <div
          role="meter"
          aria-label="Respuestas preparadas hoy"
          aria-valuemin={0}
          aria-valuemax={u.runs_limit}
          aria-valuenow={u.runs_today}
          className="h-2 w-full overflow-hidden rounded-full bg-surface"
        >
          <div
            className="h-full bg-foreground"
            style={{
              width: `${Math.min(100, (u.runs_today / Math.max(1, u.runs_limit)) * 100)}%`,
            }}
          />
        </div>
        <p className="text-sm text-muted">
          Al llegar al límite, los mensajes siguen llegando y el equipo responde
          a mano hasta mañana.
        </p>
      </section>

      <section aria-labelledby="month" className="flex flex-col gap-3">
        <h2 id="month" className="font-semibold">
          Últimos 30 días
        </h2>
        <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {[
            [
              "Enviadas tal cual",
              u.drafts_approved,
              percent(u.drafts_approved),
            ],
            [
              "Editadas antes de enviar",
              u.drafts_edited,
              percent(u.drafts_edited),
            ],
            ["Descartadas", u.drafts_rejected, percent(u.drafts_rejected)],
            ["Marcadas para revisar", u.drafts_needing_review, null],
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
            ? "Aún no se ha decidido ninguna respuesta."
            : `Se tarda una media de ${u.median_minutes_to_decision} minutos en aprobar o descartar una respuesta.`}{" "}
          Cuantas menos haya que editar, mejor está funcionando el asistente.
        </p>
      </section>
    </>
  );
}
