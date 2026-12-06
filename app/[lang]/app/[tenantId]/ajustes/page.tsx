"use client";

import { useParams } from "next/navigation";
import { Suspense } from "react";

import { useTenantTitle } from "@/components/document-title";
import { useBilling, useTenant } from "@/lib/api/queries";
import { useCopy } from "@/lib/i18n/client";
import { defineCopy } from "@/lib/i18n/locale";

import { Assistant } from "./assistant";
import { ChatWidget } from "./chat-widget";
import { OpeningHours } from "./opening-hours";
import { Plan } from "./plan";
import { Resources } from "./resources";
import { Services } from "./services";
import { TimeZone } from "./time-zone";

const copy = defineCopy({
  es: {
    title: "Ajustes",
    readOnly:
      "Solo los dueños pueden cambiar estos datos. Tú puedes consultarlos.",
    onThisPage: "En esta página",
    // In the order a new business fills them in.
    sections: [
      ["#services", "Servicios"],
      ["#resources", "Quién atiende"],
      ["#hours", "Horario"],
      ["#assistant", "Asistente"],
      ["#chat", "Chat"],
      ["#plan", "Plan"],
    ],
  },
  en: {
    title: "Settings",
    readOnly: "Only owners can change these details. You can view them.",
    onThisPage: "On this page",
    sections: [
      ["#services", "Services"],
      ["#resources", "Who serves"],
      ["#hours", "Opening hours"],
      ["#assistant", "Assistant"],
      ["#chat", "Chat"],
      ["#plan", "Plan"],
    ],
  },
});

export default function SettingsPage() {
  const { tenantId } = useParams<{ tenantId: string }>();
  const tenant = useTenant(tenantId);
  const isOwner = tenant.data?.role === "owner";
  const canPay = useBilling(tenantId, false).data?.available === true;
  const t = useCopy(copy);
  useTenantTitle(t.title);

  return (
    <>
      <h1 className="text-3xl">{t.title}</h1>
      {!isOwner && <p className="text-muted">{t.readOnly}</p>}
      <nav aria-label={t.onThisPage} className="-mt-2">
        <ul className="flex flex-wrap gap-x-4 text-sm">
          {t.sections
            .filter(([href]) => href !== "#plan" || canPay)
            .map(([href, label]) => (
              <li key={href}>
                <a
                  href={href}
                  className="inline-flex min-h-11 items-center link"
                >
                  {label}
                </a>
              </li>
            ))}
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
          review={tenant.data.review_replies}
        />
      )}
      <ChatWidget tenantId={tenantId} isOwner={isOwner} />
      <Suspense>
        <Plan tenantId={tenantId} isOwner={isOwner} />
      </Suspense>
    </>
  );
}
