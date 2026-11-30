"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";

import { Button, Notice } from "@/components/ui";
import { useInboxEvents } from "@/lib/api/live";
import { explain } from "@/lib/api/messages";
import { useThreads, useWidget, type InboxFilter } from "@/lib/api/queries";
import { relativeTime } from "@/lib/format";

const FILTERS: { value: InboxFilter; label: string }[] = [
  { value: "needs_reply", label: "Por responder" },
  { value: "answered", label: "Respondidas" },
  { value: "closed", label: "Cerradas" },
];

export default function InboxPage() {
  const { tenantId } = useParams<{ tenantId: string }>();
  const [filter, setFilter] = useState<InboxFilter>("needs_reply");
  const threads = useThreads(tenantId, filter);
  const widget = useWidget(tenantId);
  useInboxEvents(tenantId);

  const items = threads.data?.pages.flatMap((page) => page.threads) ?? [];

  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight">Bandeja</h1>

      {widget.isSuccess && widget.data === null && (
        <Notice>
          Para recibir mensajes, añade el chat a tu web desde{" "}
          <Link href={`/app/${tenantId}/ajustes#chat`} className="underline">
            Ajustes
          </Link>
          .
        </Notice>
      )}

      <div role="tablist" aria-label="Conversaciones" className="flex gap-2">
        {FILTERS.map((f) => (
          <button
            key={f.value}
            type="button"
            role="tab"
            aria-selected={filter === f.value}
            onClick={() => setFilter(f.value)}
            className="min-h-11 rounded-full border border-line px-4 text-sm aria-selected:border-foreground aria-selected:bg-foreground aria-selected:text-background"
          >
            {f.label}
          </button>
        ))}
      </div>

      <div
        role="tabpanel"
        aria-label={FILTERS.find((f) => f.value === filter)?.label}
      >
        {threads.isPending && <p className="text-muted">Cargando…</p>}
        {threads.isError && (
          <Notice tone="error">{explain(threads.error)}</Notice>
        )}
        {threads.isSuccess && items.length === 0 && (
          <p className="text-muted">
            {filter === "needs_reply"
              ? "Nada pendiente. Las conversaciones nuevas aparecerán aquí."
              : "No hay conversaciones aquí."}
          </p>
        )}
        {items.length > 0 && (
          <ul className="flex flex-col divide-y divide-line rounded-lg border border-line">
            {items.map((thread) => (
              <li key={thread.id}>
                <Link
                  href={`/app/${tenantId}/bandeja/${thread.id}`}
                  className="flex flex-col gap-1 px-4 py-3 hover:bg-surface"
                >
                  <span className="flex items-baseline justify-between gap-3">
                    <span className="flex min-w-0 items-center gap-2">
                      <span className="truncate font-medium">
                        {thread.contact_name}
                      </span>
                      {thread.status === "awaiting_approval" && (
                        <span className="shrink-0 rounded-full bg-foreground px-2 py-0.5 text-xs text-background">
                          Respuesta lista
                        </span>
                      )}
                    </span>
                    <time
                      dateTime={thread.last_message_at}
                      className="shrink-0 text-sm text-muted"
                    >
                      {relativeTime(thread.last_message_at)}
                    </time>
                  </span>
                  <span className="line-clamp-2 text-sm text-muted">
                    {thread.last_direction === "outbound" && "Tú: "}
                    {thread.preview}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        )}
        {threads.hasNextPage && (
          <div className="mt-4">
            <Button
              variant="secondary"
              disabled={threads.isFetchingNextPage}
              onClick={() => threads.fetchNextPage()}
            >
              {threads.isFetchingNextPage ? "Cargando…" : "Ver más"}
            </Button>
          </div>
        )}
      </div>
    </>
  );
}
