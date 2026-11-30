"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, useSyncExternalStore } from "react";

import { AuthCard, Button, Notice } from "@/components/ui";
import { api, call } from "@/lib/api/client";
import { useExplain } from "@/lib/api/messages";
import { keys } from "@/lib/api/queries";
import { authClient } from "@/lib/auth-client";
import { useCopy } from "@/lib/i18n/client";
import { defineCopy } from "@/lib/i18n/locale";

const copy = defineCopy({
  es: {
    status: {
      expired: "Esta invitación ha caducado. Pide otra a quien te la envió.",
      used: "Esta invitación ya se ha usado.",
      revoked: "Esta invitación se ha cancelado.",
    } as Record<string, string>,
    invalid: "Esta invitación no es válida.",
    invitation: "Invitación",
    missing:
      "Falta el enlace de invitación. Ábrelo desde el mensaje que te enviaron.",
    invited: "Te han invitado a un equipo",
    signInFirst:
      "Para unirte, entra con tu cuenta o crea una. Volverás aquí después.",
    signUp: "Crear cuenta",
    signIn: "Entrar",
    checking: "Comprobando…",
    invitesBefore: "te invita a unirte como",
    asOwner: "dueño",
    asStaff: "parte del equipo",
    joining: "Uniéndote…",
    join: "Unirme",
  },
  en: {
    status: {
      expired:
        "This invitation has expired. Ask whoever sent it for a new one.",
      used: "This invitation has already been used.",
      revoked: "This invitation has been cancelled.",
    } as Record<string, string>,
    invalid: "This invitation is not valid.",
    invitation: "Invitation",
    missing:
      "The invitation link is missing. Open it from the message you were sent.",
    invited: "You have been invited to a team",
    signInFirst:
      "To join, sign in or create an account. You will come back here afterwards.",
    signUp: "Create account",
    signIn: "Sign in",
    checking: "Checking…",
    invitesBefore: "invites you to join as",
    asOwner: "an owner",
    asStaff: "part of the team",
    joining: "Joining…",
    join: "Join",
  },
});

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
  const t = useCopy(copy);
  const explain = useExplain();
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
      <AuthCard title={t.invitation}>
        <Notice tone="error">{t.missing}</Notice>
      </AuthCard>
    );
  }

  if (session.isPending)
    return <AuthCard title={t.invitation}>{null}</AuthCard>;

  if (!session.data) {
    const next = encodeURIComponent(`/invitacion#${token}`);
    return (
      <AuthCard title={t.invited}>
        <p className="text-muted">{t.signInFirst}</p>
        <div className="flex flex-wrap gap-3">
          <Link
            href={`/registro?next=${next}`}
            className="inline-flex min-h-11 items-center rounded-lg bg-foreground px-4 text-sm font-medium text-background"
          >
            {t.signUp}
          </Link>
          <Link
            href={`/entrar?next=${next}`}
            className="inline-flex min-h-11 items-center rounded-lg border border-line px-4 text-sm font-medium"
          >
            {t.signIn}
          </Link>
        </div>
      </AuthCard>
    );
  }

  return (
    <AuthCard title={t.invited}>
      {preview.isPending && <p className="text-muted">{t.checking}</p>}
      {preview.isError && (
        <Notice tone="error">{explain(preview.error)}</Notice>
      )}
      {preview.data &&
        (preview.data.status === "valid" ? (
          <>
            <p>
              <strong>{preview.data.tenant_name}</strong> {t.invitesBefore}{" "}
              {preview.data.role === "owner" ? t.asOwner : t.asStaff}.
            </p>
            {error && <Notice tone="error">{error}</Notice>}
            <Button onClick={accept} disabled={accepting}>
              {accepting ? t.joining : t.join}
            </Button>
          </>
        ) : (
          <Notice tone="error">
            {t.status[preview.data.status] ?? t.invalid}
          </Notice>
        ))}
    </AuthCard>
  );
}
