"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState, type FormEvent } from "react";

import { AuthCard, Button, Notice, TextField } from "@/components/ui";
import { authClient } from "@/lib/auth-client";
import { useCopy } from "@/lib/i18n/client";
import { defineCopy } from "@/lib/i18n/locale";

const copy = defineCopy({
  es: {
    expired: "El enlace ha caducado o ya se ha usado.",
    title: "Elige una contraseña nueva",
    changed: "Contraseña cambiada.",
    signIn: "Entra con ella",
    missing: "Falta el enlace.",
    askAgain: "Pide otro",
    password: "Contraseña nueva",
    hint: "Al menos 10 caracteres.",
    saving: "Guardando…",
    save: "Guardar",
  },
  en: {
    expired: "The link has expired or has already been used.",
    title: "Choose a new password",
    changed: "Password changed.",
    signIn: "Sign in with it",
    missing: "The link is missing.",
    askAgain: "Ask for another",
    password: "New password",
    hint: "At least 10 characters.",
    saving: "Saving…",
    save: "Save",
  },
});

export function ResetPasswordForm() {
  const params = useSearchParams();
  const token = params.get("token");
  const t = useCopy(copy);
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(
    params.get("error") ? t.expired : null,
  );
  const [pending, setPending] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token) return;
    setPending(true);
    setError(null);
    const { error } = await authClient.resetPassword({
      newPassword: String(new FormData(event.currentTarget).get("password")),
      token,
    });
    setPending(false);
    if (error) setError(t.expired);
    else setDone(true);
  }

  return (
    <AuthCard title={t.title}>
      {done ? (
        <Notice tone="success">
          {t.changed}{" "}
          <Link href="/entrar" className="underline">
            {t.signIn}
          </Link>
          .
        </Notice>
      ) : !token || error ? (
        <Notice tone="error">
          {error ?? t.missing}{" "}
          <Link href="/recuperar" className="underline">
            {t.askAgain}
          </Link>
          .
        </Notice>
      ) : (
        <form onSubmit={submit} className="flex flex-col gap-4" noValidate>
          <TextField
            label={t.password}
            name="password"
            type="password"
            autoComplete="new-password"
            required
            minLength={10}
            hint={t.hint}
          />
          <Button type="submit" disabled={pending}>
            {pending ? t.saving : t.save}
          </Button>
        </form>
      )}
    </AuthCard>
  );
}
