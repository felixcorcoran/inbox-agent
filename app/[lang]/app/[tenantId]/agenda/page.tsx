"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useMemo, useState } from "react";

import { useTenantTitle } from "@/components/document-title";
import { Button, Notice } from "@/components/ui";
import { useExplain } from "@/lib/api/messages";
import {
  useBookings,
  useCancelBooking,
  useTenant,
  type Booking,
} from "@/lib/api/queries";
import { useCopy, useFormat } from "@/lib/i18n/client";
import { defineCopy } from "@/lib/i18n/locale";

const DAYS = 14;

const copy = defineCopy({
  es: {
    title: "Agenda",
    next: (days: number) => `Citas de los próximos ${days} días.`,
    empty:
      "No hay citas. Aparecen aquí cuando apruebas una respuesta que las propone.",
    with: "con",
    conversation: "Conversación",
    confirmCancel: (name: string) =>
      `¿Anular la cita de ${name}? El hueco quedará libre; avísale desde la conversación.`,
    cancel: "Anular",
  },
  en: {
    title: "Appointments",
    next: (days: number) => `Appointments in the next ${days} days.`,
    empty:
      "No appointments. They show up here when you approve a reply that proposes one.",
    with: "with",
    conversation: "Conversation",
    confirmCancel: (name: string) =>
      `Cancel ${name}'s appointment? The slot will be free again; let them know from the conversation.`,
    cancel: "Cancel",
  },
});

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
  const t = useCopy(copy);
  useTenantTitle(t.title);
  const { tag } = useFormat();
  const explain = useExplain();

  const byDay = useMemo(() => {
    const day = new Intl.DateTimeFormat(tag, {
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
  }, [bookings.data, timeZone, tag]);

  const time = new Intl.DateTimeFormat(tag, {
    timeZone,
    hour: "2-digit",
    minute: "2-digit",
  });

  return (
    <>
      <h1 className="text-3xl">{t.title}</h1>
      <p className="text-muted">{t.next(DAYS)}</p>
      {bookings.isError && (
        <Notice tone="error">{explain(bookings.error)}</Notice>
      )}
      {cancel.isError && <Notice tone="error">{explain(cancel.error)}</Notice>}
      {bookings.isSuccess && byDay.length === 0 && (
        <p className="text-muted">{t.empty}</p>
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
                  {booking.service} · {booking.contact_name} · {t.with}{" "}
                  {booking.resource}
                </span>
                {booking.thread_id && (
                  <Link
                    href={`/app/${tenantId}/bandeja/${booking.thread_id}`}
                    className="text-sm link"
                  >
                    {t.conversation}
                  </Link>
                )}
                {booking.status === "confirmed" && (
                  <Button
                    variant="danger"
                    disabled={cancel.isPending}
                    onClick={() => {
                      if (window.confirm(t.confirmCancel(booking.contact_name)))
                        cancel.mutate(booking.id);
                    }}
                  >
                    {t.cancel}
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
