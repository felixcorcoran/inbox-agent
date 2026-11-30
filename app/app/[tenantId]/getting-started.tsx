"use client";

import Link from "next/link";

import {
  useOpeningHours,
  useResources,
  useServices,
  useWidget,
} from "@/lib/api/queries";

/**
 * What a new business still has to do before customers can write and the
 * assistant can offer appointments. Hidden once everything is done.
 */
export function GettingStarted({
  tenantId,
  isOwner,
}: {
  tenantId: string;
  isOwner: boolean;
}) {
  const services = useServices(tenantId);
  const resources = useResources(tenantId);
  const hours = useOpeningHours(tenantId);
  const widget = useWidget(tenantId);
  if (
    !services.isSuccess ||
    !resources.isSuccess ||
    !hours.isSuccess ||
    !widget.isSuccess
  )
    return null;

  const settings = `/app/${tenantId}/ajustes`;
  const steps = [
    {
      done: services.data.some((s) => s.active),
      label: "Añade lo que ofreces, con su duración y su precio",
      href: `${settings}#services`,
    },
    {
      done: resources.data.some((r) => r.active),
      label: "Di quién atiende: una persona o un puesto por cita a la vez",
      href: `${settings}#resources`,
    },
    {
      done: hours.data.intervals.length > 0,
      label: "Pon tu horario",
      href: `${settings}#hours`,
    },
    {
      done: widget.data !== null,
      label: "Activa el chat y pégalo en tu web",
      href: `${settings}#chat`,
    },
  ];
  const left = steps.filter((s) => !s.done).length;
  if (left === 0) return null;

  return (
    <section
      aria-labelledby="getting-started"
      className="flex flex-col gap-3 rounded-lg border border-line px-4 py-4"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="getting-started" className="font-semibold">
          Para empezar
        </h2>
        <span className="text-sm text-muted">
          {steps.length - left} de {steps.length} hechos
        </span>
      </div>
      {!isOwner && (
        <p className="text-sm text-muted">
          Estos pasos los hace quien sea dueño del negocio.
        </p>
      )}
      <ol className="flex flex-col gap-1">
        {steps.map((step, index) => (
          <li key={step.href} className="flex items-center gap-3">
            <span
              aria-hidden
              className={`flex size-6 shrink-0 items-center justify-center rounded-full border text-xs ${
                step.done
                  ? "border-ok bg-ok text-background"
                  : "border-line text-muted"
              }`}
            >
              {step.done ? "✓" : index + 1}
            </span>
            {step.done ? (
              <span className="text-muted line-through">
                {step.label}
                <span className="sr-only"> (hecho)</span>
              </span>
            ) : isOwner ? (
              <Link
                href={step.href}
                className="flex min-h-11 items-center underline"
              >
                {step.label}
              </Link>
            ) : (
              <span className="flex min-h-11 items-center">{step.label}</span>
            )}
          </li>
        ))}
      </ol>
      {widget.data && (
        <p className="text-sm text-muted">
          Puedes escribirte como si fueras un cliente desde{" "}
          <Link href={`/w/${widget.data.public_key}`} className="underline">
            el chat
          </Link>
          .
        </p>
      )}
    </section>
  );
}
