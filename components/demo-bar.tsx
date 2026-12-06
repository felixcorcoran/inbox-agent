"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { useWidget } from "@/lib/api/queries";
import { useCopy, useFormat } from "@/lib/i18n/client";
import { defineCopy } from "@/lib/i18n/locale";

const copy = defineCopy({
  es: {
    intro:
      "Escribe como si fueras un cliente: el asistente te responde al momento y, si eliges hora, reserva la cita. Lo verás todo en la bandeja.",
    deleted: (when: string) => ` Se borra el ${when}.`,
    writeAsCustomer: "Escribir como cliente",
    realAccount: "Crear una cuenta de verdad",
    customerChat: "Chat del cliente",
    asCustomerSees: "Así lo ve tu cliente",
    close: "Cerrar",
  },
  en: {
    intro:
      "Write as if you were a customer: the assistant answers right away and, if you pick a time, books it. You will see it all in the inbox. The sample business's data is in Spanish.",
    deleted: (when: string) => ` It is deleted on ${when}.`,
    writeAsCustomer: "Write as a customer",
    realAccount: "Create a real account",
    customerChat: "Customer chat",
    asCustomerSees: "What your customer sees",
    close: "Close",
  },
});

/**
 * In a demo: what this is, and the customer's chat next to the inbox, so one
 * person can play both parts.
 */
export function DemoBar({
  tenantId,
  expiresAt,
}: {
  tenantId: string;
  expiresAt: string | null;
}) {
  const widget = useWidget(tenantId);
  const t = useCopy(copy);
  const { tag } = useFormat();
  const [open, setOpen] = useState(false);
  const closeButton = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (open) closeButton.current?.focus();
    // On wide screens the page moves aside for the panel instead of hiding under it.
    document.body.classList.toggle("demo-chat-open", open);
    return () => document.body.classList.remove("demo-chat-open");
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) =>
      event.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  const until = expiresAt
    ? new Intl.DateTimeFormat(tag, {
        weekday: "long",
        hour: "2-digit",
        minute: "2-digit",
      }).format(new Date(expiresAt))
    : null;

  return (
    <>
      <div className="bg-foreground text-background dark:border-b dark:border-line dark:bg-surface dark:text-foreground">
        <div className="mx-auto flex w-full max-w-3xl flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3 text-sm">
          <p className="flex flex-1 items-baseline gap-2">
            <strong className="shrink-0 rounded border border-background/50 px-1.5 text-xs font-bold dark:border-foreground/40">
              Demo
            </strong>
            <span>
              {t.intro}
              {until && t.deleted(until)}
            </span>
          </p>
          <button
            type="button"
            onClick={() => setOpen(true)}
            disabled={!widget.data}
            className="min-h-11 rounded-lg bg-background px-4 font-semibold text-foreground disabled:opacity-50 dark:bg-accent dark:text-accent-ink"
          >
            {t.writeAsCustomer}
          </button>
          <Link
            href="/registro"
            className="font-semibold text-background hover:underline dark:text-accent"
          >
            {t.realAccount}
          </Link>
        </div>
      </div>

      {open && widget.data && (
        <div
          role="dialog"
          aria-modal="false"
          aria-label={t.customerChat}
          className="fixed inset-0 z-50 flex flex-col bg-background lg:inset-auto lg:top-4 lg:right-4 lg:bottom-4 lg:w-[380px] lg:rounded-2xl lg:border lg:border-line lg:shadow-xl"
        >
          <div className="flex items-center justify-between border-b border-line px-4 py-2">
            <span className="text-sm font-medium">{t.asCustomerSees}</span>
            <button
              ref={closeButton}
              type="button"
              onClick={() => setOpen(false)}
              className="min-h-11 text-sm link"
            >
              {t.close}
            </button>
          </div>
          <iframe
            title={t.customerChat}
            src={`/w/${widget.data.public_key}`}
            className="w-full flex-1 lg:rounded-b-2xl"
          />
        </div>
      )}
    </>
  );
}
