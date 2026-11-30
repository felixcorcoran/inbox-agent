"use client";

import { type FormEvent } from "react";

import { Button, Notice, TextField } from "@/components/ui";
import { useExplain } from "@/lib/api/messages";
import {
  useCreateResource,
  useResources,
  useUpdateResource,
} from "@/lib/api/queries";
import { useCopy } from "@/lib/i18n/client";
import { defineCopy } from "@/lib/i18n/locale";

const copy = defineCopy({
  es: {
    title: "Quién atiende",
    lead: "Cada persona o puesto atiende una cita a la vez. Con dos, se pueden dar dos citas a la misma hora.",
    archived: " (archivado)",
    archive: "Archivar",
    restore: "Recuperar",
    name: "Nombre",
    placeholder: "Ana, o Sillón 1",
    add: "Añadir",
  },
  en: {
    title: "Who serves customers",
    lead: "Each person or station takes one appointment at a time. With two, two appointments can be booked at the same time.",
    archived: " (archived)",
    archive: "Archive",
    restore: "Restore",
    name: "Name",
    placeholder: "Ana, or Chair 1",
    add: "Add",
  },
});

export function Resources({
  tenantId,
  isOwner,
}: {
  tenantId: string;
  isOwner: boolean;
}) {
  const resources = useResources(tenantId);
  const create = useCreateResource(tenantId);
  const update = useUpdateResource(tenantId);
  const t = useCopy(copy);
  const explain = useExplain();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const name = String(new FormData(formElement).get("name")).trim();
    if (!name) return;
    await create.mutateAsync(name);
    formElement.reset();
  }

  return (
    <section aria-labelledby="resources" className="flex flex-col gap-3">
      <h2 id="resources" className="text-lg font-semibold">
        {t.title}
      </h2>
      <p className="text-sm text-muted">{t.lead}</p>
      {update.isError && <Notice tone="error">{explain(update.error)}</Notice>}
      {resources.data && resources.data.length > 0 && (
        <ul className="flex flex-col divide-y divide-line rounded-lg border border-line">
          {resources.data.map((resource) => (
            <li
              key={resource.id}
              className="flex flex-wrap items-center justify-between gap-3 px-4 py-3"
            >
              <span className="font-medium">
                {resource.name}
                {!resource.active && (
                  <span className="text-muted">{t.archived}</span>
                )}
              </span>
              {isOwner && (
                <Button
                  variant="secondary"
                  disabled={update.isPending}
                  onClick={() =>
                    update.mutate({
                      resource_id: resource.id,
                      active: !resource.active,
                    })
                  }
                >
                  {resource.active ? t.archive : t.restore}
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
      {isOwner && (
        <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
          <div className="flex-1">
            <TextField
              label={t.name}
              name="name"
              required
              maxLength={80}
              placeholder={t.placeholder}
            />
          </div>
          <Button type="submit" disabled={create.isPending}>
            {t.add}
          </Button>
        </form>
      )}
      {create.isError && <Notice tone="error">{explain(create.error)}</Notice>}
    </section>
  );
}
