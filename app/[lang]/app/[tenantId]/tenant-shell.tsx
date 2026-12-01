"use client";

import Link from "next/link";
import { useParams, usePathname } from "next/navigation";
import type { ReactNode } from "react";

import { AppHeader } from "@/components/app-header";
import { DemoBar } from "@/components/demo-bar";
import { Notice } from "@/components/ui";
import { ApiProblem } from "@/lib/api/client";
import { useTenant } from "@/lib/api/queries";
import { useCopy } from "@/lib/i18n/client";
import { defineCopy } from "@/lib/i18n/locale";

const copy = defineCopy({
  es: {
    inbox: "Bandeja",
    agenda: "Agenda",
    availability: "Disponibilidad",
    settings: "Ajustes",
    usage: "Uso",
    team: "Equipo",
    loading: "Cargando…",
    notFound: "Este negocio no existe o no formas parte de él.",
    failed: "No hemos podido cargar el negocio. Recarga la página.",
    back: "Volver a tus negocios",
  },
  en: {
    inbox: "Inbox",
    agenda: "Appointments",
    availability: "Availability",
    settings: "Settings",
    usage: "Usage",
    team: "Team",
    loading: "Loading…",
    notFound: "This business does not exist or you are not part of it.",
    failed: "We could not load the business. Reload the page.",
    back: "Back to your businesses",
  },
});

export function TenantShell({ children }: { children: ReactNode }) {
  const { tenantId } = useParams<{ tenantId: string }>();
  const pathname = usePathname();
  const tenant = useTenant(tenantId);
  const t = useCopy(copy);

  const links = [
    { href: `/app/${tenantId}`, label: t.inbox },
    { href: `/app/${tenantId}/agenda`, label: t.agenda },
    { href: `/app/${tenantId}/disponibilidad`, label: t.availability },
    { href: `/app/${tenantId}/ajustes`, label: t.settings },
    { href: `/app/${tenantId}/uso`, label: t.usage },
    { href: `/app/${tenantId}/equipo`, label: t.team },
  ];

  return (
    <>
      <AppHeader title={tenant.data?.name}>
        {tenant.data && (
          <>
            {links.map((link) => (
              <Link
                key={link.href}
                href={link.href}
                aria-current={pathname === link.href ? "page" : undefined}
                className="flex min-h-11 items-center border-b-[3px] border-transparent text-muted hover:text-foreground aria-[current=page]:border-accent aria-[current=page]:font-semibold aria-[current=page]:text-foreground"
              >
                {link.label}
              </Link>
            ))}
          </>
        )}
      </AppHeader>
      {tenant.data?.is_demo && (
        <DemoBar tenantId={tenantId} expiresAt={tenant.data.expires_at} />
      )}
      <main className="mx-auto flex w-full max-w-3xl flex-col gap-6 px-4 py-8">
        {tenant.isPending && <p className="text-muted">{t.loading}</p>}
        {tenant.isError && (
          <Notice tone="error">
            {tenant.error instanceof ApiProblem && tenant.error.status === 404
              ? t.notFound
              : t.failed}{" "}
            <Link href="/app" className="underline">
              {t.back}
            </Link>
          </Notice>
        )}
        {tenant.isSuccess && children}
      </main>
    </>
  );
}
