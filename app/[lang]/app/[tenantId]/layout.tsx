import { Suspense } from "react";

import { TenantShell } from "./tenant-shell";

// The business id comes from the URL, so this part cannot be prerendered:
// Suspense lets the rest of the page stream while it loads.
export default function TenantLayout({
  children,
}: LayoutProps<"/[lang]/app/[tenantId]">) {
  return (
    <Suspense>
      <TenantShell>{children}</TenantShell>
    </Suspense>
  );
}
