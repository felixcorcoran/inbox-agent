"use client";

import { type FormEvent } from "react";

import { Button, Notice, TextField } from "@/components/ui";
import { explain } from "@/lib/api/messages";
import {
  useAddDocument,
  useDeleteDocument,
  useDocuments,
  useUpdateTenant,
} from "@/lib/api/queries";

const STATUS = {
  pending: "Preparando…",
  ready: "Lista",
  failed: "No se pudo preparar",
} as const;

export function Assistant({
  tenantId,
  isOwner,
  enabled,
}: {
  tenantId: string;
  isOwner: boolean;
  enabled: boolean;
}) {
  const update = useUpdateTenant(tenantId);
  const documents = useDocuments(tenantId);
  const add = useAddDocument(tenantId);
  const remove = useDeleteDocument(tenantId);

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
      <h2 id="assistant" className="text-lg font-semibold">
        Asistente
      </h2>
      <p className="text-sm text-muted">
        Prepara una respuesta a cada mensaje con tus servicios, precios, horario
        y notas, y propone la cita si la piden. Nada se envía ni se reserva
        hasta que alguien del equipo lo aprueba.
      </p>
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
        Preparar respuestas automáticamente
      </label>
      {update.isError && <Notice tone="error">{explain(update.error)}</Notice>}

      <h3 className="mt-2 font-medium">Notas para el asistente</h3>
      <p className="text-sm text-muted">
        Lo que no está en servicios ni horario: dónde estáis, dónde aparcar,
        cómo cancelar, cuidados después del servicio… El asistente solo dirá lo
        que ponga aquí, y te enseñará de qué nota lo saca.
      </p>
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
                  {STATUS[document.status]} · {document.characters} caracteres
                </span>
              </div>
              {isOwner && (
                <Button
                  variant="secondary"
                  disabled={remove.isPending}
                  onClick={() => {
                    if (window.confirm(`¿Borrar la nota «${document.title}»?`))
                      remove.mutate(document.id);
                  }}
                >
                  Borrar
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
            label="Título"
            name="title"
            required
            maxLength={120}
            placeholder="Cómo llegar"
          />
          <div className="flex flex-col gap-1.5">
            <label htmlFor="note-content" className="text-sm font-medium">
              Texto
            </label>
            <textarea
              id="note-content"
              name="content"
              required
              maxLength={200000}
              rows={6}
              placeholder="Estamos en la calle Larios 5. Hay aparcamiento público en la plaza de la Marina."
              className="rounded-lg border border-line bg-background px-3 py-2 text-base outline-none focus:border-foreground"
            />
          </div>
          {add.isError && <Notice tone="error">{explain(add.error)}</Notice>}
          <div>
            <Button type="submit" disabled={add.isPending}>
              {add.isPending ? "Guardando…" : "Añadir nota"}
            </Button>
          </div>
        </form>
      )}
    </section>
  );
}
