"use client";

import Link from "next/link";

import {
  useOpeningHours,
  useResources,
  useServices,
  useWidget,
} from "@/lib/api/queries";
import { useCopy } from "@/lib/i18n/client";
import { defineCopy } from "@/lib/i18n/locale";

const copy = defineCopy({
  es: {
    services: "Añade lo que ofreces, con su duración y su precio",
    resources: "Di quién atiende: una persona o un puesto por cita a la vez",
    hours: "Pon tu horario",
    chat: "Activa el chat y pégalo en tu web",
    title: "Para empezar",
    progress: (done: number, total: number) => `${done} de ${total} hechos`,
    ownersDoThis: "Estos pasos los hace quien sea dueño del negocio.",
    done: " (hecho)",
    tryBefore: "Puedes escribirte como si fueras un cliente desde",
    tryLink: "el chat",
  },
  en: {
    services: "Add what you offer, with its duration and price",
    resources:
      "Say who serves customers: one person or station per appointment",
    hours: "Set your opening hours",
    chat: "Turn on the chat and paste it into your website",
    title: "Getting started",
    progress: (done: number, total: number) => `${done} of ${total} done`,
    ownersDoThis: "These steps are done by an owner of the business.",
    done: " (done)",
    tryBefore: "You can write to yourself as a customer from",
    tryLink: "the chat",
  },
});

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
  const t = useCopy(copy);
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
      label: t.services,
      href: `${settings}#services`,
    },
    {
      done: resources.data.some((r) => r.active),
      label: t.resources,
      href: `${settings}#resources`,
    },
    {
      done: hours.data.intervals.length > 0,
      label: t.hours,
      href: `${settings}#hours`,
    },
    {
      done: widget.data !== null,
      label: t.chat,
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
          {t.title}
        </h2>
        <span className="text-sm text-muted">
          {t.progress(steps.length - left, steps.length)}
        </span>
      </div>
      {!isOwner && <p className="text-sm text-muted">{t.ownersDoThis}</p>}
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
                <span className="sr-only">{t.done}</span>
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
          {t.tryBefore}{" "}
          <Link href={`/w/${widget.data.public_key}`} className="underline">
            {t.tryLink}
          </Link>
          .
        </p>
      )}
    </section>
  );
}
