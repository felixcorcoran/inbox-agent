"use client";

import Link from "next/link";
import { useParams, usePathname } from "next/navigation";
import type { ReactNode } from "react";

import { AppHeader } from "@/components/app-header";
import { DemoBar } from "@/components/demo-bar";
import { Notice } from "@/components/ui";
import { ApiProblem } from "@/lib/api/client";
import { useTenant } from "@/lib/api/queries";

export function TenantShell({ children }: { children: ReactNode }) {
  const { tenantId } = useParams<{ tenantId: string }>();
  const pathname = usePathname();
  const tenant = useTenant(tenantId);

  const links = [
    { href: `/app/${tenantId}`, label: "Bandeja" },
    { href: `/app/${tenantId}/agenda`, label: "Agenda" },
    { href: `/app/${tenantId}/disponibilidad`, label: "Disponibilidad" },
    { href: `/app/${tenantId}/ajustes`, label: "Ajustes" },
    { href: `/app/${tenantId}/uso`, label: "Uso" },
    { href: `/app/${tenantId}/equipo`, label: "Equipo" },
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
                className="flex min-h-11 items-center border-b-2 border-transparent aria-[current=page]:border-foreground aria-[current=page]:font-medium"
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
        {tenant.isPending && <p className="text-muted">Cargando…</p>}
        {tenant.isError && (
          <Notice tone="error">
            {tenant.error instanceof ApiProblem && tenant.error.status === 404
              ? "Este negocio no existe o no formas parte de él."
              : "No hemos podido cargar el negocio. Recarga la página."}{" "}
            <Link href="/app" className="underline">
              Volver a tus negocios
            </Link>
          </Notice>
        )}
        {tenant.isSuccess && children}
      </main>
    </>
  );
}
