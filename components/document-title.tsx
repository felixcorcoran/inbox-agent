"use client";

import { useParams } from "next/navigation";
import { useEffect } from "react";

import { useTenant } from "@/lib/api/queries";
import { BRAND } from "@/lib/brand";

/**
 * Sets the tab title from a client page: "Agenda · Peluquería Demo ·
 * inbox-agent". Pages rendered on the server use `metadata` instead.
 */
export function useDocumentTitle(...parts: (string | undefined | false)[]) {
  const title = [...parts.filter(Boolean), BRAND].join(" · ");
  useEffect(() => {
    document.title = title;
  }, [title]);
}

/** The same, as a component that renders nothing, for server components. */
export function DocumentTitle({ parts }: { parts: (string | undefined)[] }) {
  useDocumentTitle(...parts);
  return null;
}

/** For the pages of a business: "Agenda · Peluquería Demo · inbox-agent". */
export function useTenantTitle(...parts: (string | undefined | false)[]) {
  const { tenantId } = useParams<{ tenantId: string }>();
  const tenant = useTenant(tenantId);
  useDocumentTitle(...parts, tenant.data?.name);
}
