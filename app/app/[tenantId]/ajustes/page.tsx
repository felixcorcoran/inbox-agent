"use client";

import { useParams } from "next/navigation";
import { Suspense } from "react";

import { useTenant } from "@/lib/api/queries";

import { Assistant } from "./assistant";
import { ChatWidget } from "./chat-widget";
import { OpeningHours } from "./opening-hours";
import { Plan } from "./plan";
import { Resources } from "./resources";
import { Services } from "./services";
import { TimeZone } from "./time-zone";

export default function SettingsPage() {
  const { tenantId } = useParams<{ tenantId: string }>();
  const tenant = useTenant(tenantId);
  const isOwner = tenant.data?.role === "owner";

  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight">Ajustes</h1>
      {!isOwner && (
        <p className="text-muted">
          Solo los dueños pueden cambiar estos datos. Tú puedes consultarlos.
        </p>
      )}
      <Suspense>
        <Plan tenantId={tenantId} isOwner={isOwner} />
      </Suspense>
      <ChatWidget tenantId={tenantId} isOwner={isOwner} />
      {tenant.data && (
        <Assistant
          tenantId={tenantId}
          isOwner={isOwner}
          enabled={tenant.data.assistant_enabled}
        />
      )}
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
    </>
  );
}
