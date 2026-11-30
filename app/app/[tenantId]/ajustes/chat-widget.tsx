"use client";

import { useState, useSyncExternalStore, type FormEvent } from "react";

import { Button, Notice, TextField } from "@/components/ui";
import { explain } from "@/lib/api/messages";
import { usePutWidget, useRotateWidgetKey, useWidget } from "@/lib/api/queries";

function useOrigin(): string {
  return useSyncExternalStore(
    () => () => {},
    () => window.location.origin,
    () => "",
  );
}

export function ChatWidget({
  tenantId,
  isOwner,
}: {
  tenantId: string;
  isOwner: boolean;
}) {
  const widget = useWidget(tenantId);
  const put = usePutWidget(tenantId);
  const rotate = useRotateWidgetKey(tenantId);
  const origin = useOrigin();
  const [copied, setCopied] = useState(false);
  const failed = put.error ?? rotate.error;

  const snippet = widget.data
    ? `<script src="${origin}/widget.js" data-key="${widget.data.public_key}" async></script>`
    : "";

  async function addSite(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const site = String(new FormData(formElement).get("site")).trim();
    if (!site || !widget.data) return;
    await put.mutateAsync({
      allowed_origins: [...widget.data.allowed_origins, site],
      active: widget.data.active,
    });
    formElement.reset();
  }

  async function copy() {
    await navigator.clipboard.writeText(snippet);
    setCopied(true);
  }

  return (
    <section
      id="chat"
      aria-labelledby="chat-title"
      className="flex flex-col gap-3"
    >
      <h2 id="chat-title" className="text-lg font-semibold">
        Chat para tu web
      </h2>
      {failed && <Notice tone="error">{explain(failed)}</Notice>}

      {widget.isSuccess && widget.data === null && (
        <>
          <p className="text-muted">
            Un botón en tu web para que los clientes te escriban. Los mensajes
            llegan a la bandeja.
          </p>
          {isOwner ? (
            <div>
              <Button
                disabled={put.isPending}
                onClick={() =>
                  put.mutate({ allowed_origins: [], active: true })
                }
              >
                Activar el chat
              </Button>
            </div>
          ) : (
            <p className="text-muted">Un dueño del negocio puede activarlo.</p>
          )}
        </>
      )}

      {widget.data && (
        <>
          {!widget.data.active && (
            <Notice>
              El chat está desactivado: no aparece en ninguna web.
            </Notice>
          )}
          <p className="text-sm">
            Pega esto en tu web, antes de <code>&lt;/body&gt;</code>:
          </p>
          <code className="block break-all rounded-lg bg-surface px-3 py-2 text-sm">
            {snippet}
          </code>
          <div className="flex flex-wrap gap-3">
            <Button variant="secondary" onClick={copy}>
              {copied ? "Copiado" : "Copiar"}
            </Button>
            <a
              href={`/w/${widget.data.public_key}`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex min-h-11 items-center rounded-lg border border-line px-4 text-sm font-medium"
            >
              Probar el chat
            </a>
          </div>

          <h3 className="mt-2 font-medium">Webs donde puede aparecer</h3>
          <p className="text-sm text-muted">
            Por seguridad, el chat solo se muestra en las direcciones que pongas
            aquí.
          </p>
          {widget.data.allowed_origins.length > 0 ? (
            <ul className="flex flex-col divide-y divide-line rounded-lg border border-line">
              {widget.data.allowed_origins.map((site) => (
                <li
                  key={site}
                  className="flex flex-wrap items-center justify-between gap-3 px-4 py-2"
                >
                  <span className="break-all">{site}</span>
                  {isOwner && (
                    <Button
                      variant="secondary"
                      disabled={put.isPending}
                      onClick={() =>
                        put.mutate({
                          allowed_origins: widget.data!.allowed_origins.filter(
                            (s) => s !== site,
                          ),
                          active: widget.data!.active,
                        })
                      }
                    >
                      Quitar
                    </Button>
                  )}
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-muted">Todavía ninguna.</p>
          )}
          {isOwner && (
            <>
              <form
                onSubmit={addSite}
                className="flex flex-wrap items-end gap-3"
              >
                <div className="flex-1">
                  <TextField
                    label="Dirección de tu web"
                    name="site"
                    inputMode="url"
                    placeholder="https://www.tunegocio.es"
                  />
                </div>
                <Button type="submit" disabled={put.isPending}>
                  Añadir
                </Button>
              </form>
              <div className="flex flex-wrap gap-3">
                <Button
                  variant="secondary"
                  disabled={put.isPending}
                  onClick={() =>
                    put.mutate({
                      allowed_origins: widget.data!.allowed_origins,
                      active: !widget.data!.active,
                    })
                  }
                >
                  {widget.data.active
                    ? "Desactivar el chat"
                    : "Activar el chat"}
                </Button>
                <Button
                  variant="danger"
                  disabled={rotate.isPending}
                  onClick={() => {
                    if (
                      window.confirm(
                        "El fragmento que tienes en tu web dejará de funcionar y tendrás que pegar el nuevo. ¿Seguir?",
                      )
                    )
                      rotate.mutate();
                  }}
                >
                  Cambiar la clave
                </Button>
              </div>
            </>
          )}
        </>
      )}
    </section>
  );
}
