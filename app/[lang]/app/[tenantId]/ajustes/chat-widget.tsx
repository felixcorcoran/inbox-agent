"use client";

import { useState, useSyncExternalStore, type FormEvent } from "react";

import { Button, Notice, TextField } from "@/components/ui";
import { useExplain } from "@/lib/api/messages";
import { usePutWidget, useRotateWidgetKey, useWidget } from "@/lib/api/queries";
import { useCopy } from "@/lib/i18n/client";
import { defineCopy } from "@/lib/i18n/locale";

const copy = defineCopy({
  es: {
    title: "Chat para tu web",
    lead: "Un botón en tu web para que los clientes te escriban. Los mensajes llegan a la bandeja.",
    turnOn: "Activar el chat",
    turnOff: "Desactivar el chat",
    ownerCan: "Un dueño del negocio puede activarlo.",
    isOff: "El chat está desactivado: no aparece en ninguna web.",
    pasteBefore: "Pega esto en tu web, antes de",
    copied: "Copiado",
    copy: "Copiar",
    tryIt: "Probar el chat",
    sites: "Webs donde puede aparecer",
    sitesLead:
      "Por seguridad, el chat solo se muestra en las direcciones que pongas aquí.",
    remove: "Quitar",
    noneYet: "Todavía ninguna.",
    site: "Dirección de tu web",
    sitePlaceholder: "https://www.tunegocio.es",
    add: "Añadir",
    confirmRotate:
      "El fragmento que tienes en tu web dejará de funcionar y tendrás que pegar el nuevo. ¿Seguir?",
    rotate: "Cambiar la clave",
  },
  en: {
    title: "Chat for your website",
    lead: "A button on your website so customers can write to you. Messages arrive in the inbox.",
    turnOn: "Turn on the chat",
    turnOff: "Turn off the chat",
    ownerCan: "An owner of the business can turn it on.",
    isOff: "The chat is turned off: it does not appear on any website.",
    pasteBefore: "Paste this into your website, before",
    copied: "Copied",
    copy: "Copy",
    tryIt: "Try the chat",
    sites: "Websites where it can appear",
    sitesLead:
      "For security, the chat only shows on the addresses you add here.",
    remove: "Remove",
    noneYet: "None yet.",
    site: "Your website's address",
    sitePlaceholder: "https://www.yourbusiness.com",
    add: "Add",
    confirmRotate:
      "The snippet on your website will stop working and you will need to paste the new one. Continue?",
    rotate: "Change the key",
  },
});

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
  const t = useCopy(copy);
  const explain = useExplain();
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

  async function copySnippet() {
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
        {t.title}
      </h2>
      {failed && <Notice tone="error">{explain(failed)}</Notice>}

      {widget.isSuccess && widget.data === null && (
        <>
          <p className="text-muted">{t.lead}</p>
          {isOwner ? (
            <div>
              <Button
                disabled={put.isPending}
                onClick={() =>
                  put.mutate({ allowed_origins: [], active: true })
                }
              >
                {t.turnOn}
              </Button>
            </div>
          ) : (
            <p className="text-muted">{t.ownerCan}</p>
          )}
        </>
      )}

      {widget.data && (
        <>
          {!widget.data.active && <Notice>{t.isOff}</Notice>}
          <p className="text-sm">
            {t.pasteBefore} <code>&lt;/body&gt;</code>:
          </p>
          <code className="block break-all rounded-lg bg-surface px-3 py-2 text-sm">
            {snippet}
          </code>
          <div className="flex flex-wrap gap-3">
            <Button variant="secondary" onClick={copySnippet}>
              {copied ? t.copied : t.copy}
            </Button>
            <a
              href={`/w/${widget.data.public_key}`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex min-h-11 items-center rounded-lg border border-line px-4 text-sm font-medium"
            >
              {t.tryIt}
            </a>
          </div>

          <h3 className="mt-2 font-medium">{t.sites}</h3>
          <p className="text-sm text-muted">{t.sitesLead}</p>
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
                      {t.remove}
                    </Button>
                  )}
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-muted">{t.noneYet}</p>
          )}
          {isOwner && (
            <>
              <form
                onSubmit={addSite}
                className="flex flex-wrap items-end gap-3"
              >
                <div className="flex-1">
                  <TextField
                    label={t.site}
                    name="site"
                    inputMode="url"
                    placeholder={t.sitePlaceholder}
                  />
                </div>
                <Button type="submit" disabled={put.isPending}>
                  {t.add}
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
                  {widget.data.active ? t.turnOff : t.turnOn}
                </Button>
                <Button
                  variant="danger"
                  disabled={rotate.isPending}
                  onClick={() => {
                    if (window.confirm(t.confirmRotate)) rotate.mutate();
                  }}
                >
                  {t.rotate}
                </Button>
              </div>
            </>
          )}
        </>
      )}
    </section>
  );
}
