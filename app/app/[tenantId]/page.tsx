"use client";

import Link from "next/link";
import { useParams } from "next/navigation";

import { useTenant } from "@/lib/api/queries";

export default function InboxPage() {
  const { tenantId } = useParams<{ tenantId: string }>();
  const tenant = useTenant(tenantId);

  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight">Bandeja</h1>
      <p className="text-muted">
        Aquí llegarán los mensajes de tus clientes con la respuesta ya
        preparada. Llega en el hito M3.
      </p>
      {tenant.data?.role === "owner" && (
        <p>
          Mientras tanto, puedes{" "}
          <Link href={`/app/${tenantId}/equipo`} className="underline">
            invitar a tu equipo
          </Link>
          .
        </p>
      )}
    </>
  );
}
