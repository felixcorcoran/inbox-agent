"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useMemo, useState } from "react";

import { Notice } from "@/components/ui";
import { explain } from "@/lib/api/messages";
import {
  useAvailability,
  useResources,
  useServices,
  useTenant,
  type Slot,
} from "@/lib/api/queries";
import { formatDuration } from "@/lib/format";

const DAYS = 7;

function today(timeZone: string): string {
  // en-CA formats dates as YYYY-MM-DD.
  return new Intl.DateTimeFormat("en-CA", { timeZone }).format(new Date());
}

export default function AvailabilityPage() {
  const { tenantId } = useParams<{ tenantId: string }>();
  const tenant = useTenant(tenantId);
  const services = useServices(tenantId);
  const resources = useResources(tenantId);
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
    () => groupByDay(availability.data?.slots ?? [], timeZone),
    [availability.data, timeZone],
  );

  if (services.isSuccess && active.length === 0) {
    return (
      <>
        <h1 className="text-2xl font-semibold tracking-tight">
          Disponibilidad
        </h1>
        <Notice>
          Para ver huecos libres, añade al menos un servicio, quién atiende y el
          horario en{" "}
          <Link href={`/app/${tenantId}/ajustes`} className="underline">
            Ajustes
          </Link>
          .
        </Notice>
      </>
    );
  }

  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight">Disponibilidad</h1>
      <p className="text-muted">
        Los huecos que el asistente podrá ofrecer: dentro del horario, con
        alguien libre, y como pronto dentro de una hora.
      </p>
      <div className="flex flex-wrap gap-4">
        <label className="flex flex-col gap-1.5 text-sm font-medium">
          Servicio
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
          Desde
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
        <p className="text-muted">Calculando…</p>
      )}
      {availability.isError && (
        <Notice tone="error">{explain(availability.error)}</Notice>
      )}
      {availability.isSuccess && byDay.length === 0 && (
        <Notice>
          No hay huecos libres en estos {DAYS} días. Revisa el horario y quién
          atiende en{" "}
          <Link href={`/app/${tenantId}/ajustes`} className="underline">
            Ajustes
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
                  {timeOf(slot.start, timeZone)}
                  <span className="sr-only">
                    , con{" "}
                    {slot.resource_ids
                      .map((id) => names.get(id) ?? "?")
                      .join(" o ")}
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

function timeOf(iso: string, timeZone: string): string {
  return new Intl.DateTimeFormat("es-ES", {
    timeZone,
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(iso));
}

function groupByDay(slots: Slot[], timeZone: string) {
  const dayFormat = new Intl.DateTimeFormat("es-ES", {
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
