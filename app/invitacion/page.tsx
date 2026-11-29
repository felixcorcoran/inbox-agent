"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, useSyncExternalStore } from "react";

import { AuthCard, Button, Notice } from "@/components/ui";
import { api, call } from "@/lib/api/client";
import { explain } from "@/lib/api/messages";
import { keys } from "@/lib/api/queries";
import { authClient } from "@/lib/auth-client";

const statusMessage: Record<string, string> = {
  expired: "Esta invitación ha caducado. Pide otra a quien te la envió.",
  used: "Esta invitación ya se ha usado.",
  revoked: "Esta invitación se ha cancelado.",
};

// The token travels after "#", which the browser never sends to a server.
function useToken(): string | null {
  return useSyncExternalStore(
    (onChange) => {
      window.addEventListener("hashchange", onChange);
      return () => window.removeEventListener("hashchange", onChange);
    },
    () => window.location.hash.slice(1) || null,
    () => null,
  );
}

export default function InvitationPage() {
  const token = useToken();
  const session = authClient.useSession();
  const router = useRouter();
  const queryClient = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const [accepting, setAccepting] = useState(false);

  const preview = useQuery({
    queryKey: ["invitation", token],
    enabled: Boolean(token && session.data),
    queryFn: () =>
      call(
        api.POST("/api/v1/invitations:preview", { body: { token: token! } }),
      ),
  });

  async function accept() {
    setAccepting(true);
    setError(null);
    try {
      const { tenant_id } = await call(
        api.POST("/api/v1/invitations:accept", { body: { token: token! } }),
      );
      await queryClient.invalidateQueries({ queryKey: keys.me });
      router.push(`/app/${tenant_id}`);
    } catch (problem) {
      setError(explain(problem));
      setAccepting(false);
    }
  }

  if (!token) {
    return (
      <AuthCard title="Invitación">
        <Notice tone="error">
          Falta el enlace de invitación. Ábrelo desde el mensaje que te
          enviaron.
        </Notice>
      </AuthCard>
    );
  }

  if (session.isPending) return <AuthCard title="Invitación">{null}</AuthCard>;

  if (!session.data) {
    const next = encodeURIComponent(`/invitacion#${token}`);
    return (
      <AuthCard title="Te han invitado a un equipo">
        <p className="text-muted">
          Para unirte, entra con tu cuenta o crea una. Volverás aquí después.
        </p>
        <div className="flex flex-wrap gap-3">
          <Link
            href={`/registro?next=${next}`}
            className="inline-flex min-h-11 items-center rounded-lg bg-foreground px-4 text-sm font-medium text-background"
          >
            Crear cuenta
          </Link>
          <Link
            href={`/entrar?next=${next}`}
            className="inline-flex min-h-11 items-center rounded-lg border border-line px-4 text-sm font-medium"
          >
            Entrar
          </Link>
        </div>
      </AuthCard>
    );
  }

  return (
    <AuthCard title="Te han invitado a un equipo">
      {preview.isPending && <p className="text-muted">Comprobando…</p>}
      {preview.isError && (
        <Notice tone="error">{explain(preview.error)}</Notice>
      )}
      {preview.data &&
        (preview.data.status === "valid" ? (
          <>
            <p>
              <strong>{preview.data.tenant_name}</strong> te invita a unirte
              como{" "}
              {preview.data.role === "owner" ? "dueño" : "parte del equipo"}.
            </p>
            {error && <Notice tone="error">{error}</Notice>}
            <Button onClick={accept} disabled={accepting}>
              {accepting ? "Uniéndote…" : "Unirme"}
            </Button>
          </>
        ) : (
          <Notice tone="error">
            {statusMessage[preview.data.status] ??
              "Esta invitación no es válida."}
          </Notice>
        ))}
    </AuthCard>
  );
}
