"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useParams } from "next/navigation";
import {
  useEffect,
  useRef,
  useState,
  useSyncExternalStore,
  type FormEvent,
} from "react";

import { Button, Notice, TextField } from "@/components/ui";
import { ApiProblem, call, publicApi } from "@/lib/api/client";
import { useCopy, useFormat } from "@/lib/i18n/client";
import { defineCopy } from "@/lib/i18n/locale";

// The customer's browser picks the language, not the business's settings.
const copy = defineCopy({
  es: {
    unavailable: "Este chat no está disponible ahora mismo.",
    errors: {
      tooMany:
        "Has enviado muchos mensajes seguidos. Prueba dentro de un rato.",
      invalid: "Revisa los datos: el email no parece válido o falta algo.",
      failed: "No se ha podido enviar. Inténtalo de nuevo.",
    },
    intro: (business: string) =>
      `Escribe tu pregunta y ${business || "el negocio"} te responderá aquí.`,
    name: "Tu nombre",
    email: "Email (opcional)",
    emailHint: "Si lo dejas, también te llegará la respuesta por email.",
    message: "Mensaje",
    sending: "Enviando…",
    send: "Enviar",
    you: "Tú: ",
    received: "Recibido. Te responderán aquí en cuanto puedan.",
    write: "Escribe un mensaje",
  },
  en: {
    unavailable: "This chat is not available right now.",
    errors: {
      tooMany: "You have sent many messages in a row. Try again in a while.",
      invalid:
        "Check the details: the email does not look valid or something is missing.",
      failed: "It could not be sent. Please try again.",
    },
    intro: (business: string) =>
      `Write your question and ${business || "the business"} will answer you here.`,
    name: "Your name",
    email: "Email (optional)",
    emailHint: "If you leave it, the reply will also reach you by email.",
    message: "Message",
    sending: "Sending…",
    send: "Send",
    you: "You: ",
    received: "Received. They will answer you here as soon as they can.",
    write: "Write a message",
  },
});

type SendError = keyof (typeof copy)["es"]["errors"];

// The conversation's token lives in this iframe's storage, under our own
// origin, so the business's page cannot read it.
const storageKey = (key: string) => `inbox-agent:thread:${key}`;

function readToken(key: string): string | null {
  try {
    return window.localStorage.getItem(storageKey(key));
  } catch {
    return null;
  }
}

function saveToken(key: string, token: string | null) {
  try {
    if (token) window.localStorage.setItem(storageKey(key), token);
    else window.localStorage.removeItem(storageKey(key));
  } catch {
    // Private mode or blocked storage: the chat still works until reload.
  }
}

const listeners = new Set<() => void>();
function useStoredToken(
  key: string,
): [string | null, (t: string | null) => void] {
  const token = useSyncExternalStore(
    (onChange) => {
      listeners.add(onChange);
      return () => listeners.delete(onChange);
    },
    () => readToken(key),
    () => null,
  );
  return [
    token,
    (next) => {
      saveToken(key, next);
      listeners.forEach((l) => l());
    },
  ];
}

function useVisible(): boolean {
  return useSyncExternalStore(
    (onChange) => {
      document.addEventListener("visibilitychange", onChange);
      return () => document.removeEventListener("visibilitychange", onChange);
    },
    () => document.visibilityState === "visible",
    () => true,
  );
}

export function Chat() {
  const { key } = useParams<{ key: string }>();
  const [token, setToken] = useStoredToken(key);
  const t = useCopy(copy);

  const info = useQuery({
    queryKey: ["widget", key],
    queryFn: () =>
      call(
        publicApi.GET("/api/v1/widget/{public_key}", {
          params: { path: { public_key: key } },
        }),
      ),
  });

  if (info.isError) {
    return (
      <Shell title="Chat">
        <Notice tone="error">{t.unavailable}</Notice>
      </Shell>
    );
  }
  const name = info.data?.business_name ?? "";
  return (
    <Shell title={name}>
      {info.isPending ? null : token ? (
        <Conversation token={token} onLost={() => setToken(null)} />
      ) : (
        <Start widgetKey={key} onStarted={setToken} business={name} />
      )}
    </Shell>
  );
}

function Shell({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  return (
    <main className="flex h-dvh flex-col bg-background">
      <header className="border-b border-line px-4 py-3">
        <h1 className="truncate font-semibold">{title}</h1>
      </header>
      {children}
    </main>
  );
}

function Start({
  widgetKey,
  business,
  onStarted,
}: {
  widgetKey: string;
  business: string;
  onStarted: (token: string) => void;
}) {
  const t = useCopy(copy);
  const [error, setError] = useState<SendError | null>(null);
  const [pending, setPending] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const email = String(form.get("email")).trim();
    setPending(true);
    setError(null);
    try {
      const opened = await call(
        publicApi.POST("/api/v1/widget/{public_key}/threads", {
          params: { path: { public_key: widgetKey } },
          body: {
            name: String(form.get("name")).trim(),
            email: email || null,
            body: String(form.get("body")).trim(),
          },
        }),
      );
      onStarted(opened.token);
    } catch (problem) {
      setError(
        problem instanceof ApiProblem && problem.status === 429
          ? "tooMany"
          : problem instanceof ApiProblem && problem.status === 422
            ? "invalid"
            : "failed",
      );
      setPending(false);
    }
  }

  return (
    <form
      onSubmit={submit}
      className="flex flex-1 flex-col gap-4 overflow-y-auto p-4"
    >
      <p className="text-sm text-muted">{t.intro(business)}</p>
      <TextField
        label={t.name}
        name="name"
        required
        maxLength={80}
        autoComplete="name"
      />
      <TextField
        label={t.email}
        name="email"
        type="email"
        autoComplete="email"
        hint={t.emailHint}
      />
      <div className="flex flex-col gap-1.5">
        <label htmlFor="body" className="text-sm font-medium">
          {t.message}
        </label>
        <textarea
          id="body"
          name="body"
          required
          maxLength={2000}
          rows={4}
          className="rounded-lg border border-line bg-background px-3 py-2 text-base outline-none focus:border-foreground"
        />
      </div>
      {error && <Notice tone="error">{t.errors[error]}</Notice>}
      <Button type="submit" disabled={pending}>
        {pending ? t.sending : t.send}
      </Button>
    </form>
  );
}

function Conversation({
  token,
  onLost,
}: {
  token: string;
  onLost: () => void;
}) {
  const queryClient = useQueryClient();
  const visible = useVisible();
  const t = useCopy(copy);
  const { tag } = useFormat();
  const [error, setError] = useState<SendError | null>(null);
  const [pending, setPending] = useState(false);
  const end = useRef<HTMLDivElement>(null);

  const thread = useQuery({
    queryKey: ["widget-thread", token],
    // Every 5 s while the chat is on screen; not at all when it is hidden.
    refetchInterval: visible ? 5000 : false,
    queryFn: () =>
      call(
        publicApi.GET("/api/v1/widget/thread", {
          params: { header: { "X-Thread-Token": token } },
        }),
      ),
  });

  const lost =
    thread.error instanceof ApiProblem && thread.error.status === 404;
  useEffect(() => {
    if (lost) onLost();
  }, [lost, onLost]);

  const count = thread.data?.messages.length ?? 0;
  useEffect(() => {
    end.current?.scrollIntoView({ block: "end" });
  }, [count]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const body = String(new FormData(formElement).get("body")).trim();
    if (!body) return;
    setPending(true);
    setError(null);
    try {
      await call(
        publicApi.POST("/api/v1/widget/thread/messages", {
          params: { header: { "X-Thread-Token": token } },
          body: { body },
        }),
      );
      formElement.reset();
      await queryClient.invalidateQueries({
        queryKey: ["widget-thread", token],
      });
    } catch (problem) {
      setError(
        problem instanceof ApiProblem && problem.status === 429
          ? "tooMany"
          : "failed",
      );
    }
    setPending(false);
  }

  const waiting = thread.data?.messages.at(-1)?.direction === "inbound";
  const time = new Intl.DateTimeFormat(tag, {
    hour: "2-digit",
    minute: "2-digit",
  });

  return (
    <>
      <ol
        aria-live="polite"
        className="flex flex-1 flex-col gap-2 overflow-y-auto p-4"
      >
        {thread.data?.messages.map((message) => (
          <li
            key={message.id}
            className={`max-w-[85%] rounded-2xl px-3 py-2 ${
              message.direction === "inbound"
                ? "self-end bg-foreground text-background"
                : "self-start bg-surface"
            }`}
          >
            <span className="sr-only">
              {message.direction === "inbound"
                ? t.you
                : `${thread.data.business_name}: `}
            </span>
            <p className="whitespace-pre-wrap break-words">{message.body}</p>
            <time
              dateTime={message.created_at}
              className="mt-1 block text-right text-xs opacity-70"
            >
              {time.format(new Date(message.created_at))}
            </time>
          </li>
        ))}
        {waiting && (
          <li className="self-start text-sm text-muted">{t.received}</li>
        )}
      </ol>
      <div ref={end} />
      {error && (
        <div className="px-4">
          <Notice tone="error">{t.errors[error]}</Notice>
        </div>
      )}
      <form onSubmit={submit} className="flex gap-2 border-t border-line p-3">
        <label htmlFor="reply" className="sr-only">
          {t.write}
        </label>
        <input
          id="reply"
          name="body"
          maxLength={2000}
          autoComplete="off"
          placeholder={t.write}
          className="min-h-11 flex-1 rounded-lg border border-line bg-background px-3 text-base outline-none focus:border-foreground"
        />
        <Button type="submit" disabled={pending}>
          {t.send}
        </Button>
      </form>
    </>
  );
}
