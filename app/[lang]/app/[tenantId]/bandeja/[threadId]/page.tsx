"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent } from "react";

import { useTenantTitle } from "@/components/document-title";
import { useArrivals } from "@/lib/arrivals";
import { Button, Notice } from "@/components/ui";
import { ApiProblem } from "@/lib/api/client";
import { useInboxEvents } from "@/lib/api/live";
import { useExplain } from "@/lib/api/messages";
import {
  useChangeThreadStatus,
  useReply,
  useTenant,
  useThread,
} from "@/lib/api/queries";
import { useCopy, useFormat } from "@/lib/i18n/client";
import { defineCopy } from "@/lib/i18n/locale";

import { DraftPanel } from "./draft-panel";

const copy = defineCopy({
  es: {
    status: {
      open: "Por responder",
      awaiting_approval: "Respuesta esperando tu revisión",
      answered: "Respondida",
      closed: "Cerrada",
    },
    changed: "El cliente ha escrito algo nuevo. Léelo y vuelve a enviar.",
    back: "Volver a la bandeja",
    loading: "Cargando…",
    inbox: "← Bandeja",
    working: "El asistente está escribiendo…",
    assistant: "Asistente",
    orWrite: "O escribe tú la respuesta",
    yourReply: "Tu respuesta",
    sending: "Enviando…",
    send: "Enviar respuesta",
    reopen: "Reabrir",
    close: "Cerrar conversación",
  },
  en: {
    status: {
      open: "To answer",
      awaiting_approval: "Reply waiting for your review",
      answered: "Answered",
      closed: "Closed",
    },
    changed: "The customer has written again. Read it and send again.",
    back: "Back to the inbox",
    loading: "Loading…",
    inbox: "← Inbox",
    working: "The assistant is writing…",
    assistant: "Assistant",
    orWrite: "Or write the reply yourself",
    yourReply: "Your reply",
    sending: "Sending…",
    send: "Send reply",
    reopen: "Reopen",
    close: "Close conversation",
  },
});

export default function ThreadPage() {
  const { tenantId, threadId } = useParams<{
    tenantId: string;
    threadId: string;
  }>();
  const thread = useThread(tenantId, threadId);
  const tenant = useTenant(tenantId);
  const reply = useReply(tenantId, threadId);
  const changeStatus = useChangeThreadStatus(tenantId, threadId);
  useInboxEvents(tenantId);
  const tr = useCopy(copy);
  useTenantTitle(thread.data?.contact_name);
  const { tag } = useFormat();
  const explain = useExplain();

  // One id per reply being written: a retried send cannot save it twice.
  const [replyId, setReplyId] = useState(() => crypto.randomUUID());
  const [text, setText] = useState("");
  const [notice, setNotice] = useState<string | null>(null);
  const end = useRef<HTMLDivElement>(null);
  const count = thread.data?.messages.length ?? 0;
  const arrived = useArrivals(thread.data?.messages.map((m) => m.id));

  useEffect(() => {
    end.current?.scrollIntoView({ block: "end", behavior: "smooth" });
  }, [count]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!thread.data || !text.trim()) return;
    setNotice(null);
    try {
      await reply.mutateAsync({
        id: replyId,
        body: text.trim(),
        expected_version: thread.data.version,
      });
      setText("");
      setReplyId(crypto.randomUUID());
    } catch (error) {
      if (error instanceof ApiProblem && error.type === "thread-changed") {
        // Keep the text: the person reads the new message and decides.
        setNotice(tr.changed);
        setReplyId(crypto.randomUUID());
      }
    }
  }

  if (thread.isError) {
    return (
      <Notice tone="error">
        {explain(thread.error)}{" "}
        <Link href={`/app/${tenantId}`} className="link">
          {tr.back}
        </Link>
      </Notice>
    );
  }
  if (!thread.data) return <p className="text-muted">{tr.loading}</p>;

  const t = thread.data;
  const time = new Intl.DateTimeFormat(tag, {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });

  return (
    <>
      <div className="flex flex-col gap-1">
        <Link href={`/app/${tenantId}`} className="text-sm link">
          {tr.inbox}
        </Link>
        <h1 className="text-3xl">{t.contact_name}</h1>
        <p className="text-sm text-muted">
          {tr.status[t.status]}
          {t.contact_email && <> · {t.contact_email}</>}
        </p>
      </div>

      <ol className="flex flex-col gap-3">
        {t.messages.map((message) => (
          <li
            key={message.id}
            className={`max-w-[85%] rounded-2xl px-4 py-3 ${
              message.direction === "inbound"
                ? "self-start bg-surface"
                : "self-end bg-accent text-accent-ink"
            } ${arrived(message.id) ? "message-in" : ""}`}
          >
            <span className="mb-1 block text-xs opacity-70">
              {message.direction === "inbound"
                ? t.contact_name
                : (message.author_name ?? tr.assistant)}
              {" · "}
              <time dateTime={message.created_at}>
                {time.format(new Date(message.created_at))}
              </time>
            </span>
            <p className="whitespace-pre-wrap break-words">{message.body}</p>
          </li>
        ))}
      </ol>
      <div ref={end} />

      {t.assistant_working && !t.draft && (
        <p role="status" className="message-in text-muted">
          {tr.working}
        </p>
      )}
      {t.draft && (
        <DraftPanel
          // A new draft starts with its own text, not the previous one's edits.
          key={t.draft.id}
          tenantId={tenantId}
          threadId={threadId}
          draft={t.draft}
          version={t.version}
          timeZone={tenant.data?.timezone ?? "Europe/Madrid"}
        />
      )}

      {notice && <Notice>{notice}</Notice>}
      {reply.isError &&
        !(
          reply.error instanceof ApiProblem &&
          reply.error.type === "thread-changed"
        ) && <Notice tone="error">{explain(reply.error)}</Notice>}

      <form onSubmit={submit} className="flex flex-col gap-3">
        <label htmlFor="reply" className="text-sm font-medium">
          {t.draft ? tr.orWrite : tr.yourReply}
        </label>
        <textarea
          id="reply"
          value={text}
          onChange={(e) => setText(e.target.value)}
          maxLength={4000}
          rows={4}
          className="rounded-lg border border-line bg-background px-3 py-2 text-base outline-none focus:border-accent"
        />
        <div className="flex flex-wrap gap-3">
          <Button type="submit" disabled={reply.isPending || !text.trim()}>
            {reply.isPending ? tr.sending : tr.send}
          </Button>
          <Button
            variant="secondary"
            disabled={changeStatus.isPending}
            onClick={() =>
              changeStatus.mutate(t.status === "closed" ? "open" : "closed")
            }
          >
            {t.status === "closed" ? tr.reopen : tr.close}
          </Button>
        </div>
      </form>
    </>
  );
}
