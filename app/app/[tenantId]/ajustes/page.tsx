"use client";

import { useParams } from "next/navigation";
import { Suspense } from "react";

import { useBilling, useTenant } from "@/lib/api/queries";

import { Assistant } from "./assistant";
import { ChatWidget } from "./chat-widget";
import { OpeningHours } from "./opening-hours";
import { Plan } from "./plan";
import { Resources } from "./resources";
import { Services } from "./services";
import { TimeZone } from "./time-zone";

// In the order a new business fills them in.
const SECTIONS = [
  ["#services", "Servicios"],
  ["#resources", "Quién atiende"],
  ["#hours", "Horario"],
  ["#assistant", "Asistente"],
  ["#chat", "Chat"],
  ["#plan", "Plan"],
] as const;

export default function SettingsPage() {
  const { tenantId } = useParams<{ tenantId: string }>();
  const tenant = useTenant(tenantId);
  const isOwner = tenant.data?.role === "owner";
  const canPay = useBilling(tenantId, false).data?.available === true;

  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight">Ajustes</h1>
      {!isOwner && (
        <p className="text-muted">
          Solo los dueños pueden cambiar estos datos. Tú puedes consultarlos.
        </p>
      )}
      <nav aria-label="En esta página" className="-mt-2">
        <ul className="flex flex-wrap gap-x-4 text-sm">
          {SECTIONS.filter(([href]) => href !== "#plan" || canPay).map(
            ([href, label]) => (
              <li key={href}>
                <a
                  href={href}
                  className="inline-flex min-h-11 items-center underline"
                >
                  {label}
                </a>
              </li>
            ),
          )}
        </ul>
      </nav>
      <Services tenantId={tenantId} isOwner={isOwner} />
      <Resources tenantId={tenantId} isOwner={isOwner} />
      <OpeningHours tenantId={tenantId} isOwner={isOwner} />
      {tenant.data && (
        <TimeZone
          tenantId={tenantId}
          isOwner={isOwner}
          current={tenant.data.timezone}
        />
      )}
      {tenant.data && (
        <Assistant
          tenantId={tenantId}
          isOwner={isOwner}
          enabled={tenant.data.assistant_enabled}
        />
      )}
      <ChatWidget tenantId={tenantId} isOwner={isOwner} />
      <Suspense>
        <Plan tenantId={tenantId} isOwner={isOwner} />
      </Suspense>
    </>
  );
}
