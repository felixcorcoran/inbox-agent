"use client";

import { useState, type FormEvent } from "react";

import { Button, Notice, TextField } from "@/components/ui";
import { explain } from "@/lib/api/messages";
import {
  useCreateService,
  useServices,
  useUpdateService,
} from "@/lib/api/queries";
import { formatDuration, formatPrice, parseEuros } from "@/lib/format";

const DURATIONS = [15, 20, 30, 45, 60, 75, 90, 120, 150, 180, 240];

export function Services({
  tenantId,
  isOwner,
}: {
  tenantId: string;
  isOwner: boolean;
}) {
  const services = useServices(tenantId);
  const create = useCreateService(tenantId);
  const update = useUpdateService(tenantId);
  const [priceError, setPriceError] = useState<string | null>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    const price = parseEuros(String(form.get("price")));
    if (Number.isNaN(price)) {
      setPriceError("Escribe el precio en euros, por ejemplo 18 o 18,50.");
      return;
    }
    setPriceError(null);
    await create.mutateAsync({
      name: String(form.get("name")).trim(),
      duration_minutes: Number(form.get("duration")),
      price_cents: price,
    });
    formElement.reset();
  }

  return (
    <section aria-labelledby="services" className="flex flex-col gap-3">
      <h2 id="services" className="text-lg font-semibold">
        Servicios
      </h2>
      {services.data?.length === 0 && (
        <p className="text-muted">
          Aún no hay servicios. Sin ellos no se pueden ofrecer citas.
        </p>
      )}
      {update.isError && <Notice tone="error">{explain(update.error)}</Notice>}
      {services.data && services.data.length > 0 && (
        <ul className="flex flex-col divide-y divide-line rounded-lg border border-line">
          {services.data.map((service) => (
            <li
              key={service.id}
              className="flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3"
            >
              <div className="flex min-w-0 flex-1 flex-col">
                <span className="font-medium">
                  {service.name}
                  {!service.active && (
                    <span className="text-muted"> (archivado)</span>
                  )}
                </span>
                <span className="text-sm text-muted">
                  {formatDuration(service.duration_minutes)} ·{" "}
                  {formatPrice(service.price_cents)}
                </span>
              </div>
              {isOwner && (
                <Button
                  variant="secondary"
                  disabled={update.isPending}
                  onClick={() =>
                    update.mutate({
                      service_id: service.id,
                      active: !service.active,
                    })
                  }
                >
                  {service.active ? "Archivar" : "Recuperar"}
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
          <h3 className="font-medium">Añadir servicio</h3>
          <TextField
            label="Nombre"
            name="name"
            required
            maxLength={80}
            placeholder="Corte de pelo"
          />
          <div className="flex flex-wrap gap-4">
            <label className="flex flex-col gap-1.5 text-sm font-medium">
              Duración
              <select
                name="duration"
                defaultValue={30}
                className="min-h-11 rounded-lg border border-line bg-background px-2 font-normal"
              >
                {DURATIONS.map((minutes) => (
                  <option key={minutes} value={minutes}>
                    {formatDuration(minutes)}
                  </option>
                ))}
              </select>
            </label>
            <div className="flex-1">
              <TextField
                label="Precio (€)"
                name="price"
                inputMode="decimal"
                placeholder="18,50"
                hint="Déjalo vacío si el precio se da al consultar."
                error={priceError ?? undefined}
              />
            </div>
          </div>
          {create.isError && (
            <Notice tone="error">{explain(create.error)}</Notice>
          )}
          <div>
            <Button type="submit" disabled={create.isPending}>
              {create.isPending ? "Añadiendo…" : "Añadir servicio"}
            </Button>
          </div>
        </form>
      )}
    </section>
  );
}
