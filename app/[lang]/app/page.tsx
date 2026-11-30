"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { AppHeader } from "@/components/app-header";
import { Button, Notice, TextField } from "@/components/ui";
import { useCreateTenant, useMe } from "@/lib/api/queries";
import { useExplain } from "@/lib/api/messages";
import { authClient } from "@/lib/auth-client";
import { useCopy } from "@/lib/i18n/client";
import { defineCopy } from "@/lib/i18n/locale";

const copy = defineCopy({
  es: {
    role: { owner: "Dueño", staff: "Equipo" },
    hello: (name: string) => `Hola, ${name}`,
    yourBusinesses: "Tus negocios",
    loading: "Cargando…",
    failed: "No hemos podido cargar tus negocios. Recarga la página.",
    demoBefore: "Estás probando la demo.",
    demoLink: "Crea una cuenta",
    demoAfter: "para tener tu propio negocio.",
    createFirst: "Crea tu negocio",
    createAnother: "Otro negocio",
    name: "Nombre del negocio",
    namePlaceholder: "Peluquería Ana",
    creating: "Creando…",
    create: "Crear",
    cancel: "Cancelar",
    another: "Crear otro negocio",
  },
  en: {
    role: { owner: "Owner", staff: "Staff" },
    hello: (name: string) => `Hello, ${name}`,
    yourBusinesses: "Your businesses",
    loading: "Loading…",
    failed: "We could not load your businesses. Reload the page.",
    demoBefore: "You are trying the demo.",
    demoLink: "Create an account",
    demoAfter: "to have your own business.",
    createFirst: "Create your business",
    createAnother: "Another business",
    name: "Business name",
    namePlaceholder: "Ana's Salon",
    creating: "Creating…",
    create: "Create",
    cancel: "Cancel",
    another: "Create another business",
  },
});

export default function BusinessesPage() {
  const me = useMe();
  const createTenant = useCreateTenant();
  const router = useRouter();
  const t = useCopy(copy);
  const explain = useExplain();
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
          {me.data ? t.hello(me.data.name) : t.yourBusinesses}
        </h1>

        {me.isPending && <p className="text-muted">{t.loading}</p>}
        {me.isError && <Notice tone="error">{t.failed}</Notice>}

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
                    {t.role[tenant.role]}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        )}

        {anonymous && (
          <Notice>
            {t.demoBefore}{" "}
            <Link href="/registro" className="underline">
              {t.demoLink}
            </Link>{" "}
            {t.demoAfter}
          </Notice>
        )}

        {showForm ? (
          <form
            onSubmit={submit}
            className="flex flex-col gap-4 rounded-lg border border-line p-4"
          >
            <h2 className="font-semibold">
              {tenants.length === 0 ? t.createFirst : t.createAnother}
            </h2>
            <TextField
              label={t.name}
              name="name"
              required
              maxLength={120}
              placeholder={t.namePlaceholder}
              autoFocus={creating}
            />
            {createTenant.isError && (
              <Notice tone="error">{explain(createTenant.error)}</Notice>
            )}
            <div className="flex gap-3">
              <Button type="submit" disabled={createTenant.isPending}>
                {createTenant.isPending ? t.creating : t.create}
              </Button>
              {tenants.length > 0 && (
                <Button
                  type="button"
                  variant="secondary"
                  onClick={() => setCreating(false)}
                >
                  {t.cancel}
                </Button>
              )}
            </div>
          </form>
        ) : (
          me.isSuccess &&
          !anonymous && (
            <div>
              <Button variant="secondary" onClick={() => setCreating(true)}>
                {t.another}
              </Button>
            </div>
          )
        )}
      </main>
    </>
  );
}
