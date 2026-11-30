"use client";

import { type FormEvent } from "react";

import { Button, Notice, TextField } from "@/components/ui";
import { explain } from "@/lib/api/messages";
import {
  useCreateResource,
  useResources,
  useUpdateResource,
} from "@/lib/api/queries";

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
        Quién atiende
      </h2>
      <p className="text-sm text-muted">
        Cada persona o puesto atiende una cita a la vez. Con dos, se pueden dar
        dos citas a la misma hora.
      </p>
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
                  <span className="text-muted"> (archivado)</span>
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
                  {resource.active ? "Archivar" : "Recuperar"}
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
              label="Nombre"
              name="name"
              required
              maxLength={80}
              placeholder="Ana, o Sillón 1"
            />
          </div>
          <Button type="submit" disabled={create.isPending}>
            Añadir
          </Button>
        </form>
      )}
      {create.isError && <Notice tone="error">{explain(create.error)}</Notice>}
    </section>
  );
}
