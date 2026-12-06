"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useMemo, useState } from "react";

import { useTenantTitle } from "@/components/document-title";
import { Notice } from "@/components/ui";
import { useExplain } from "@/lib/api/messages";
import {
  useAvailability,
  useResources,
  useServices,
  useTenant,
  type Slot,
} from "@/lib/api/queries";
import { formatDuration } from "@/lib/format";
import { useCopy, useFormat } from "@/lib/i18n/client";
import { defineCopy } from "@/lib/i18n/locale";

const DAYS = 7;

const copy = defineCopy({
  es: {
    title: "Disponibilidad",
    setUpFirst:
      "Para ver huecos libres, añade al menos un servicio, quién atiende y el horario en",
    settings: "Ajustes",
    lead: "Los huecos que el asistente podrá ofrecer: dentro del horario, con alguien libre, y como pronto dentro de una hora.",
    service: "Servicio",
    from: "Desde",
    working: "Calculando…",
    none: (days: number) =>
      `No hay huecos libres en estos ${days} días. Revisa el horario y quién atiende en`,
    with: "con",
    or: " o ",
  },
  en: {
    title: "Availability",
    setUpFirst:
      "To see free slots, add at least one service, who serves customers and your opening hours in",
    settings: "Settings",
    lead: "The slots the assistant can offer: within opening hours, with someone free, and an hour from now at the earliest.",
    service: "Service",
    from: "From",
    working: "Working it out…",
    none: (days: number) =>
      `There are no free slots in these ${days} days. Check the opening hours and who serves customers in`,
    with: "with",
    or: " or ",
  },
});

function today(timeZone: string): string {
  // en-CA formats dates as YYYY-MM-DD.
  return new Intl.DateTimeFormat("en-CA", { timeZone }).format(new Date());
}

export default function AvailabilityPage() {
  const { tenantId } = useParams<{ tenantId: string }>();
  const tenant = useTenant(tenantId);
  const services = useServices(tenantId);
  const resources = useResources(tenantId);
  const t = useCopy(copy);
  useTenantTitle(t.title);
  const { tag } = useFormat();
  const explain = useExplain();
  const timeZone = tenant.data?.timezone ?? "Europe/Madrid";

  const active = services.data?.filter((s) => s.active) ?? [];
  const [chosen, setChosen] = useState<string | null>(null);
  const serviceId = chosen ?? active[0]?.id ?? null;
  const [from, setFrom] = useState(() => today(timeZone));
  const availability = useAvailability(tenantId, serviceId, from, DAYS);

  const names = useMemo(
    () => new Map(resources.data?.map((r) => [r.id, r.name])),
    [resources.data],
  );
  const byDay = useMemo(
    () => groupByDay(availability.data?.slots ?? [], timeZone, tag),
    [availability.data, timeZone, tag],
  );

  if (services.isSuccess && active.length === 0) {
    return (
      <>
        <h1 className="text-3xl">{t.title}</h1>
        <Notice>
          {t.setUpFirst}{" "}
          <Link href={`/app/${tenantId}/ajustes`} className="link">
            {t.settings}
          </Link>
          .
        </Notice>
      </>
    );
  }

  return (
    <>
      <h1 className="text-3xl">{t.title}</h1>
      <p className="text-muted">{t.lead}</p>
      <div className="flex flex-wrap gap-4">
        <label className="flex flex-col gap-1.5 text-sm font-medium">
          {t.service}
          <select
            value={serviceId ?? ""}
            onChange={(e) => setChosen(e.target.value)}
            className="min-h-11 rounded-lg border border-line bg-background px-2 font-normal"
          >
            {active.map((service) => (
              <option key={service.id} value={service.id}>
                {service.name} ({formatDuration(service.duration_minutes)})
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1.5 text-sm font-medium">
          {t.from}
          <input
            type="date"
            value={from}
            min={today(timeZone)}
            onChange={(e) => e.target.value && setFrom(e.target.value)}
            className="min-h-11 rounded-lg border border-line bg-background px-2 font-normal"
          />
        </label>
      </div>

      {availability.isPending && serviceId && (
        <p className="text-muted">{t.working}</p>
      )}
      {availability.isError && (
        <Notice tone="error">{explain(availability.error)}</Notice>
      )}
      {availability.isSuccess && byDay.length === 0 && (
        <Notice>
          {t.none(DAYS)}{" "}
          <Link href={`/app/${tenantId}/ajustes`} className="link">
            {t.settings}
          </Link>
          .
        </Notice>
      )}
      <div className="flex flex-col gap-4">
        {byDay.map(({ day, slots }) => (
          <section key={day} aria-label={day} className="flex flex-col gap-2">
            <h2 className="font-semibold first-letter:uppercase">{day}</h2>
            <ul className="flex flex-wrap gap-2">
              {slots.map((slot) => (
                <li
                  key={slot.start}
                  title={slot.resource_ids
                    .map((id) => names.get(id) ?? "?")
                    .join(", ")}
                  className="rounded-lg border border-line px-3 py-2 text-sm tabular-nums"
                >
                  {timeOf(slot.start, timeZone, tag)}
                  <span className="sr-only">
                    , {t.with}{" "}
                    {slot.resource_ids
                      .map((id) => names.get(id) ?? "?")
                      .join(t.or)}
                  </span>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
    </>
  );
}

function timeOf(iso: string, timeZone: string, tag: string): string {
  return new Intl.DateTimeFormat(tag, {
    timeZone,
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(iso));
}

function groupByDay(slots: Slot[], timeZone: string, tag: string) {
  const dayFormat = new Intl.DateTimeFormat(tag, {
    timeZone,
    weekday: "long",
    day: "numeric",
    month: "long",
  });
  const groups = new Map<string, Slot[]>();
  for (const slot of slots) {
    const day = dayFormat.format(new Date(slot.start));
    groups.set(day, [...(groups.get(day) ?? []), slot]);
  }
  return [...groups].map(([day, slots]) => ({ day, slots }));
}
