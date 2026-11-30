"use client";

import { useSearchParams } from "next/navigation";

import { Button, Notice } from "@/components/ui";
import { useExplain } from "@/lib/api/messages";
import { useBilling, useBillingRedirect } from "@/lib/api/queries";
import { useCopy, useFormat } from "@/lib/i18n/client";
import { defineCopy } from "@/lib/i18n/locale";

const copy = defineCopy({
  es: {
    status: {
      past_due: "El último cobro ha fallado. Stripe lo volverá a intentar.",
      canceled: "La suscripción está cancelada.",
    } as Record<string, string>,
    title: "Plan",
    onPro: "Estás en el plan",
    proLimit: ": hasta 500 respuestas del asistente al día.",
    renews: (date: string) => ` Se renueva el ${date}.`,
    free: "Gratis",
    freeLimit: (price: string) =>
      `: hasta 100 respuestas del asistente al día. Con Pro son 500, por ${price} al mes.`,
    confirming: "Estamos confirmando el pago con Stripe…",
    nowPro: "Ya estás en Pro.",
    upgrade: "Pasar a Pro",
    manage: "Gestionar suscripción",
    testMode:
      "Los pagos están en modo de prueba: no se cobra nada. Usa la tarjeta 4242 4242 4242 4242, cualquier fecha futura y cualquier CVC.",
    ownersOnly: "Solo los dueños pueden cambiar el plan.",
  },
  en: {
    status: {
      past_due: "The last payment failed. Stripe will try again.",
      canceled: "The subscription is cancelled.",
    } as Record<string, string>,
    title: "Plan",
    onPro: "You are on the",
    proLimit: " plan: up to 500 assistant replies a day.",
    renews: (date: string) => ` It renews on ${date}.`,
    free: "Free",
    freeLimit: (price: string) =>
      ` plan: up to 100 assistant replies a day. Pro gives 500, for ${price} a month.`,
    confirming: "We are confirming the payment with Stripe…",
    nowPro: "You are now on Pro.",
    upgrade: "Upgrade to Pro",
    manage: "Manage subscription",
    testMode:
      "Payments are in test mode: nothing is charged. Use the card 4242 4242 4242 4242, any future date and any CVC.",
    ownersOnly: "Only owners can change the plan.",
  },
});

export function Plan({
  tenantId,
  isOwner,
}: {
  tenantId: string;
  isOwner: boolean;
}) {
  const returned = useSearchParams().get("pago") === "hecho";
  const billing = useBilling(tenantId, returned);
  const checkout = useBillingRedirect(tenantId, "checkout");
  const portal = useBillingRedirect(tenantId, "portal");
  const t = useCopy(copy);
  const { tag } = useFormat();
  const explain = useExplain();
  const euros = new Intl.NumberFormat(tag, {
    style: "currency",
    currency: "EUR",
    maximumFractionDigits: 0,
  });
  const day = new Intl.DateTimeFormat(tag, { dateStyle: "long" });
  const data = billing.data;
  if (!data?.available) return null;

  const pro = data.plan === "pro";
  const busy = checkout.isPending || portal.isPending;
  const error = checkout.error ?? portal.error;

  return (
    <section
      id="plan"
      aria-labelledby="plan-title"
      className="flex flex-col gap-3"
    >
      <h2 id="plan-title" className="text-lg font-semibold">
        {t.title}
      </h2>
      <p>
        {pro ? (
          <>
            {t.onPro} <strong>Pro</strong>
            {t.proLimit}
            {data.current_period_end &&
              t.renews(day.format(new Date(data.current_period_end)))}
          </>
        ) : (
          <>
            {t.onPro} <strong>{t.free}</strong>
            {t.freeLimit(euros.format(data.pro_price_cents / 100))}
          </>
        )}
      </p>
      {t.status[data.status] && (
        <p className="text-muted">{t.status[data.status]}</p>
      )}
      {returned && !pro && <Notice>{t.confirming}</Notice>}
      {returned && pro && <Notice tone="success">{t.nowPro}</Notice>}
      {isOwner ? (
        <div className="flex flex-col gap-2">
          <div className="flex flex-wrap gap-2">
            {!pro && (
              <Button disabled={busy} onClick={() => checkout.mutate()}>
                {t.upgrade}
              </Button>
            )}
            {(pro || data.status !== "none") && (
              <Button
                variant="secondary"
                disabled={busy}
                onClick={() => portal.mutate()}
              >
                {t.manage}
              </Button>
            )}
          </div>
          <p className="text-sm text-muted">{t.testMode}</p>
        </div>
      ) : (
        <p className="text-sm text-muted">{t.ownersOnly}</p>
      )}
      {error && <Notice tone="error">{explain(error)}</Notice>}
    </section>
  );
}
