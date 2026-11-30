"use client";

import { useSearchParams } from "next/navigation";

import { Button, Notice } from "@/components/ui";
import { explain } from "@/lib/api/messages";
import { useBilling, useBillingRedirect } from "@/lib/api/queries";

const euros = new Intl.NumberFormat("es-ES", {
  style: "currency",
  currency: "EUR",
  maximumFractionDigits: 0,
});
const day = new Intl.DateTimeFormat("es-ES", { dateStyle: "long" });

const STATUS: Record<string, string> = {
  past_due: "El último cobro ha fallado. Stripe lo volverá a intentar.",
  canceled: "La suscripción está cancelada.",
};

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
        Plan
      </h2>
      <p>
        {pro ? (
          <>
            Estás en el plan <strong>Pro</strong>: hasta 500 respuestas del
            asistente al día.
            {data.current_period_end &&
              ` Se renueva el ${day.format(new Date(data.current_period_end))}.`}
          </>
        ) : (
          <>
            Estás en el plan <strong>Gratis</strong>: hasta 100 respuestas del
            asistente al día. Con Pro son 500, por{" "}
            {euros.format(data.pro_price_cents / 100)} al mes.
          </>
        )}
      </p>
      {STATUS[data.status] && (
        <p className="text-muted">{STATUS[data.status]}</p>
      )}
      {returned && !pro && (
        <Notice>Estamos confirmando el pago con Stripe…</Notice>
      )}
      {returned && pro && <Notice tone="success">Ya estás en Pro.</Notice>}
      {isOwner ? (
        <div className="flex flex-col gap-2">
          <div className="flex flex-wrap gap-2">
            {!pro && (
              <Button disabled={busy} onClick={() => checkout.mutate()}>
                Pasar a Pro
              </Button>
            )}
            {(pro || data.status !== "none") && (
              <Button
                variant="secondary"
                disabled={busy}
                onClick={() => portal.mutate()}
              >
                Gestionar suscripción
              </Button>
            )}
          </div>
          <p className="text-sm text-muted">
            Los pagos están en modo de prueba: no se cobra nada. Usa la tarjeta
            4242 4242 4242 4242, cualquier fecha futura y cualquier CVC.
          </p>
        </div>
      ) : (
        <p className="text-sm text-muted">
          Solo los dueños pueden cambiar el plan.
        </p>
      )}
      {error && <Notice tone="error">{explain(error)}</Notice>}
    </section>
  );
}
