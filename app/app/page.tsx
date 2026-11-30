"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { AppHeader } from "@/components/app-header";
import { Button, Notice, TextField } from "@/components/ui";
import { useCreateTenant, useMe } from "@/lib/api/queries";
import { authClient } from "@/lib/auth-client";

const roleLabel = { owner: "Dueño", staff: "Equipo" } as const;

export default function BusinessesPage() {
  const me = useMe();
  const createTenant = useCreateTenant();
  const router = useRouter();
  const [creating, setCreating] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const name = String(new FormData(event.currentTarget).get("name")).trim();
    if (!name) return;
    const tenant = await createTenant.mutateAsync(name);
    router.push(`/app/${tenant.id}`);
  }

  const session = authClient.useSession();
  const anonymous = Boolean(
    (session.data?.user as { isAnonymous?: boolean } | undefined)?.isAnonymous,
  );
  const tenants = me.data?.tenants ?? [];
  const showForm =
    !anonymous && (creating || (me.isSuccess && tenants.length === 0));

  return (
    <>
      <AppHeader />
      <main className="mx-auto flex w-full max-w-3xl flex-col gap-6 px-4 py-8">
        <h1 className="text-2xl font-semibold tracking-tight">
          {me.data ? `Hola, ${me.data.name}` : "Tus negocios"}
        </h1>

        {me.isPending && <p className="text-muted">Cargando…</p>}
        {me.isError && (
          <Notice tone="error">
            No hemos podido cargar tus negocios. Recarga la página.
          </Notice>
        )}

        {tenants.length > 0 && (
          <ul className="flex flex-col divide-y divide-line rounded-lg border border-line">
            {tenants.map((tenant) => (
              <li key={tenant.id}>
                <Link
                  href={`/app/${tenant.id}`}
                  className="flex min-h-14 items-center justify-between gap-4 px-4 hover:bg-surface"
                >
                  <span className="font-medium">{tenant.name}</span>
                  <span className="text-sm text-muted">
                    {roleLabel[tenant.role]}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        )}

        {anonymous && (
          <Notice>
            Estás probando la demo.{" "}
            <Link href="/registro" className="underline">
              Crea una cuenta
            </Link>{" "}
            para tener tu propio negocio.
          </Notice>
        )}

        {showForm ? (
          <form
            onSubmit={submit}
            className="flex flex-col gap-4 rounded-lg border border-line p-4"
          >
            <h2 className="font-semibold">
              {tenants.length === 0 ? "Crea tu negocio" : "Otro negocio"}
            </h2>
            <TextField
              label="Nombre del negocio"
              name="name"
              required
              maxLength={120}
              placeholder="Peluquería Ana"
              autoFocus={creating}
            />
            {createTenant.isError && (
              <Notice tone="error">{createTenant.error.message}</Notice>
            )}
            <div className="flex gap-3">
              <Button type="submit" disabled={createTenant.isPending}>
                {createTenant.isPending ? "Creando…" : "Crear"}
              </Button>
              {tenants.length > 0 && (
                <Button
                  type="button"
                  variant="secondary"
                  onClick={() => setCreating(false)}
                >
                  Cancelar
                </Button>
              )}
            </div>
          </form>
        ) : (
          me.isSuccess &&
          !anonymous && (
            <div>
              <Button variant="secondary" onClick={() => setCreating(true)}>
                Crear otro negocio
              </Button>
            </div>
          )
        )}
      </main>
    </>
  );
}
