"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";

import { useTenantTitle } from "@/components/document-title";
import { Button, Notice } from "@/components/ui";
import { useInboxEvents } from "@/lib/api/live";
import { useExplain } from "@/lib/api/messages";
import { useTenant, useThreads, type InboxFilter } from "@/lib/api/queries";
import { useCopy, useFormat } from "@/lib/i18n/client";
import { defineCopy } from "@/lib/i18n/locale";

import { GettingStarted } from "./getting-started";

const copy = defineCopy({
  es: {
    title: "Bandeja",
    conversations: "Conversaciones",
    filters: {
      needs_reply: "Por responder",
      answered: "Respondidas",
      closed: "Cerradas",
    } as Record<InboxFilter, string>,
    loading: "Cargando…",
    nothingPending:
      "Nada pendiente. Las conversaciones nuevas aparecerán aquí.",
    empty: "No hay conversaciones aquí.",
    replyReady: "Respuesta lista",
    you: "Tú: ",
    assistant: "Asistente: ",
    more: "Ver más",
  },
  en: {
    title: "Inbox",
    conversations: "Conversations",
    filters: {
      needs_reply: "To answer",
      answered: "Answered",
      closed: "Closed",
    } as Record<InboxFilter, string>,
    loading: "Loading…",
    nothingPending: "Nothing pending. New conversations will show up here.",
    empty: "No conversations here.",
    replyReady: "Reply ready",
    you: "You: ",
    assistant: "Assistant: ",
    more: "Show more",
  },
});

const FILTERS: InboxFilter[] = ["needs_reply", "answered", "closed"];

export default function InboxPage() {
  const { tenantId } = useParams<{ tenantId: string }>();
  const [filter, setFilter] = useState<InboxFilter>("needs_reply");
  const threads = useThreads(tenantId, filter);
  // Shared with the "to answer" tab, so it costs no request there.
  const pending = useThreads(tenantId, "needs_reply");
  const tenant = useTenant(tenantId);
  const t = useCopy(copy);
  const { relativeTime } = useFormat();
  const explain = useExplain();
  useInboxEvents(tenantId);

  const items = threads.data?.pages.flatMap((page) => page.threads) ?? [];
  const waiting = pending.data?.pages.flatMap((page) => page.threads).length;
  useTenantTitle(
    waiting
      ? `(${waiting}${pending.hasNextPage ? "+" : ""}) ${t.title}`
      : t.title,
  );

  return (
    <>
      <h1 className="text-3xl">{t.title}</h1>

      <GettingStarted
        tenantId={tenantId}
        isOwner={tenant.data?.role === "owner"}
      />

      <div role="tablist" aria-label={t.conversations} className="flex gap-2">
        {FILTERS.map((f) => (
          <button
            key={f}
            type="button"
            role="tab"
            aria-selected={filter === f}
            onClick={() => setFilter(f)}
            className="min-h-11 rounded-full border border-line px-4 text-sm font-medium aria-selected:border-accent aria-selected:bg-accent aria-selected:text-accent-ink"
          >
            {t.filters[f]}
          </button>
        ))}
      </div>

      <div role="tabpanel" aria-label={t.filters[filter]}>
        {threads.isPending && <p className="text-muted">{t.loading}</p>}
        {threads.isError && (
          <Notice tone="error">{explain(threads.error)}</Notice>
        )}
        {threads.isSuccess && items.length === 0 && (
          <p className="text-muted">
            {filter === "needs_reply" ? t.nothingPending : t.empty}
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
                        <span className="shrink-0 rounded-full bg-mark px-2 py-0.5 text-xs font-semibold text-mark-ink">
                          {t.replyReady}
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
                    {thread.last_direction === "outbound" &&
                      (thread.last_by_assistant ? t.assistant : t.you)}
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
              {threads.isFetchingNextPage ? t.loading : t.more}
            </Button>
          </div>
        )}
      </div>
    </>
  );
}
