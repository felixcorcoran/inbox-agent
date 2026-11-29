import { Suspense } from "react";

import { TenantShell } from "./tenant-shell";

// The business id comes from the URL, so this part cannot be prerendered:
// Suspense lets the rest of the page stream while it loads.
export default function TenantLayout({
  children,
}: LayoutProps<"/app/[tenantId]">) {
  return (
    <Suspense fallback={<p className="px-4 py-8 text-muted">Cargando…</p>}>
      <TenantShell>{children}</TenantShell>
    </Suspense>
  );
}
