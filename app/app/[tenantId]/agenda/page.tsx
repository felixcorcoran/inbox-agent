"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useMemo, useState } from "react";

import { Button, Notice } from "@/components/ui";
import { explain } from "@/lib/api/messages";
import {
  useBookings,
  useCancelBooking,
  useTenant,
  type Booking,
} from "@/lib/api/queries";

const DAYS = 14;

function today(timeZone: string): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone }).format(new Date());
}

export default function AgendaPage() {
  const { tenantId } = useParams<{ tenantId: string }>();
  const tenant = useTenant(tenantId);
  const timeZone = tenant.data?.timezone ?? "Europe/Madrid";
  const [from] = useState(() => today(timeZone));
  const bookings = useBookings(tenantId, from, DAYS);
  const cancel = useCancelBooking(tenantId);

  const byDay = useMemo(() => {
    const day = new Intl.DateTimeFormat("es-ES", {
      timeZone,
      weekday: "long",
      day: "numeric",
      month: "long",
    });
    const groups = new Map<string, Booking[]>();
    for (const booking of bookings.data ?? []) {
      const key = day.format(new Date(booking.start));
      groups.set(key, [...(groups.get(key) ?? []), booking]);
    }
    return [...groups];
  }, [bookings.data, timeZone]);

  const time = new Intl.DateTimeFormat("es-ES", {
    timeZone,
    hour: "2-digit",
    minute: "2-digit",
  });

  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight">Agenda</h1>
      <p className="text-muted">Citas de los próximos {DAYS} días.</p>
      {bookings.isError && (
        <Notice tone="error">{explain(bookings.error)}</Notice>
      )}
      {cancel.isError && <Notice tone="error">{explain(cancel.error)}</Notice>}
      {bookings.isSuccess && byDay.length === 0 && (
        <p className="text-muted">
          No hay citas. Aparecen aquí cuando apruebas una respuesta que las
          propone.
        </p>
      )}
      {byDay.map(([day, items]) => (
        <section key={day} aria-label={day} className="flex flex-col gap-2">
          <h2 className="font-semibold first-letter:uppercase">{day}</h2>
          <ul className="flex flex-col divide-y divide-line rounded-lg border border-line">
            {items.map((booking) => (
              <li
                key={booking.id}
                className={`flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3 ${
                  booking.status === "cancelled"
                    ? "text-muted line-through"
                    : ""
                }`}
              >
                <span className="tabular-nums">
                  {time.format(new Date(booking.start))}–
                  {time.format(new Date(booking.end))}
                </span>
                <span className="flex-1">
                  {booking.service} · {booking.contact_name} · con{" "}
                  {booking.resource}
                </span>
                {booking.thread_id && (
                  <Link
                    href={`/app/${tenantId}/bandeja/${booking.thread_id}`}
                    className="text-sm underline"
                  >
                    Conversación
                  </Link>
                )}
                {booking.status === "confirmed" && (
                  <Button
                    variant="danger"
                    disabled={cancel.isPending}
                    onClick={() => {
                      if (
                        window.confirm(
                          `¿Anular la cita de ${booking.contact_name}? El hueco quedará libre; avísale desde la conversación.`,
                        )
                      )
                        cancel.mutate(booking.id);
                    }}
                  >
                    Anular
                  </Button>
                )}
              </li>
            ))}
          </ul>
        </section>
      ))}
    </>
  );
}
