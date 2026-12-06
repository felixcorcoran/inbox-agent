"use client";

import { type FormEvent } from "react";

import { Button, Notice, TextField } from "@/components/ui";
import { useExplain } from "@/lib/api/messages";
import {
  useAddDocument,
  useDeleteDocument,
  useDocuments,
  useUpdateTenant,
} from "@/lib/api/queries";
import { useCopy } from "@/lib/i18n/client";
import { defineCopy } from "@/lib/i18n/locale";

const copy = defineCopy({
  es: {
    status: {
      pending: "Preparando…",
      ready: "Lista",
      failed: "No se pudo preparar",
    },
    characters: (n: number) => ` · ${n} caracteres`,
    title: "Asistente",
    lead: "Responde a cada mensaje al momento con tus servicios, precios, horario y notas, y reserva la cita cuando el cliente elige una hora libre. Lo que no sabe, o lo que no sale de tus datos, te lo deja a ti en la bandeja.",
    auto: "Responder con el asistente",
    review: "Revisar cada respuesta antes de enviarla",
    reviewHint:
      "El cliente espera a que alguien del equipo la apruebe. Más control, respuestas más lentas.",
    notes: "Notas para el asistente",
    notesLead:
      "Lo que no está en servicios ni horario: dónde estáis, dónde aparcar, cómo cancelar, cómo pagar… El asistente solo dirá lo que ponga aquí, y te enseñará de qué nota lo saca.",
    confirmDelete: (title: string) => `¿Borrar la nota «${title}»?`,
    delete: "Borrar",
    noteTitle: "Título",
    text: "Texto",
    saving: "Guardando…",
    add: "Añadir nota",
  },
  en: {
    status: {
      pending: "Preparing…",
      ready: "Ready",
      failed: "Could not be prepared",
    },
    characters: (n: number) => ` · ${n} characters`,
    title: "Assistant",
    lead: "It answers each message right away from your services, prices, opening hours and notes, and books the appointment once the customer picks a free time. What it does not know, or what does not come from your data, it leaves to you in the inbox.",
    auto: "Answer with the assistant",
    review: "Review every reply before it is sent",
    reviewHint:
      "The customer waits until someone on the team approves it. More control, slower replies.",
    notes: "Notes for the assistant",
    notesLead:
      "Whatever is not in services or hours: where you are, where to park, how to cancel, how to pay… The assistant will only say what is written here, and will show you which note it comes from.",
    confirmDelete: (title: string) => `Delete the note “${title}”?`,
    delete: "Delete",
    noteTitle: "Title",
    text: "Text",
    saving: "Saving…",
    add: "Add note",
  },
});

export function Assistant({
  tenantId,
  isOwner,
  enabled,
  review,
}: {
  tenantId: string;
  isOwner: boolean;
  enabled: boolean;
  review: boolean;
}) {
  const update = useUpdateTenant(tenantId);
  const documents = useDocuments(tenantId);
  const add = useAddDocument(tenantId);
  const remove = useDeleteDocument(tenantId);
  const t = useCopy(copy);
  const explain = useExplain();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    await add.mutateAsync({
      title: String(form.get("title")).trim(),
      content: String(form.get("content")).trim(),
    });
    formElement.reset();
  }

  return (
    <section aria-labelledby="assistant" className="flex flex-col gap-3">
      <h2 id="assistant" className="text-xl">
        {t.title}
      </h2>
      <p className="text-sm text-muted">{t.lead}</p>
      <label className="flex min-h-11 items-center gap-3">
        <input
          type="checkbox"
          checked={enabled}
          disabled={!isOwner || update.isPending}
          onChange={(e) =>
            update.mutate({ assistant_enabled: e.target.checked })
          }
          className="size-5"
        />
        {t.auto}
      </label>
      <label className="flex min-h-11 items-start gap-3">
        <input
          type="checkbox"
          checked={review}
          disabled={!isOwner || !enabled || update.isPending}
          onChange={(e) => update.mutate({ review_replies: e.target.checked })}
          className="mt-0.5 size-5"
        />
        <span className="flex flex-col">
          {t.review}
          <span className="text-sm text-muted">{t.reviewHint}</span>
        </span>
      </label>
      {update.isError && <Notice tone="error">{explain(update.error)}</Notice>}

      <h3 className="mt-2 font-medium">{t.notes}</h3>
      <p className="text-sm text-muted">{t.notesLead}</p>
      {remove.isError && <Notice tone="error">{explain(remove.error)}</Notice>}
      {documents.data && documents.data.length > 0 && (
        <ul className="flex flex-col divide-y divide-line rounded-lg border border-line">
          {documents.data.map((document) => (
            <li
              key={document.id}
              className="flex flex-wrap items-center justify-between gap-3 px-4 py-3"
            >
              <div className="flex flex-col">
                <span className="font-medium">{document.title}</span>
                <span className="text-sm text-muted">
                  {t.status[document.status]}
                  {t.characters(document.characters)}
                </span>
              </div>
              {isOwner && (
                <Button
                  variant="secondary"
                  disabled={remove.isPending}
                  onClick={() => {
                    if (window.confirm(t.confirmDelete(document.title)))
                      remove.mutate(document.id);
                  }}
                >
                  {t.delete}
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
      {isOwner && (
        <form
          onSubmit={submit}
          className="flex flex-col gap-4 rounded-lg border border-line p-4"
        >
          <TextField
            label={t.noteTitle}
            name="title"
            required
            maxLength={120}
          />
          <div className="flex flex-col gap-1.5">
            <label htmlFor="note-content" className="text-sm font-medium">
              {t.text}
            </label>
            <textarea
              id="note-content"
              name="content"
              required
              maxLength={200000}
              rows={6}
              className="rounded-lg border border-line bg-background px-3 py-2 text-base outline-none focus:border-accent"
            />
          </div>
          {add.isError && <Notice tone="error">{explain(add.error)}</Notice>}
          <div>
            <Button type="submit" disabled={add.isPending}>
              {add.isPending ? t.saving : t.add}
            </Button>
          </div>
        </form>
      )}
    </section>
  );
}
