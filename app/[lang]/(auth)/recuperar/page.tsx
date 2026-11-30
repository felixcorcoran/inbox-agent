"use client";

import { useState, type FormEvent } from "react";

import { AuthCard, Button, Notice, TextField } from "@/components/ui";
import { authClient } from "@/lib/auth-client";
import { useCopy } from "@/lib/i18n/client";
import { defineCopy } from "@/lib/i18n/locale";

const copy = defineCopy({
  es: {
    title: "Recupera tu contraseña",
    sent: "Si hay una cuenta con ese email, te llegará un enlace para elegir una contraseña nueva.",
    email: "Email",
    sending: "Enviando…",
    send: "Enviar enlace",
  },
  en: {
    title: "Reset your password",
    sent: "If there is an account with that email, you will get a link to choose a new password.",
    email: "Email",
    sending: "Sending…",
    send: "Send link",
  },
});

export default function ForgotPasswordPage() {
  const t = useCopy(copy);
  const [sent, setSent] = useState(false);
  const [pending, setPending] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true);
    await authClient.requestPasswordReset({
      email: String(new FormData(event.currentTarget).get("email")),
      redirectTo: "/nueva-contrasena",
    });
    setPending(false);
    // Same answer whether or not the account exists, so this page cannot be
    // used to find out who has an account.
    setSent(true);
  }

  return (
    <AuthCard title={t.title}>
      {sent ? (
        <Notice tone="success">{t.sent}</Notice>
      ) : (
        <form onSubmit={submit} className="flex flex-col gap-4" noValidate>
          <TextField
            label={t.email}
            name="email"
            type="email"
            autoComplete="email"
            required
          />
          <Button type="submit" disabled={pending}>
            {pending ? t.sending : t.send}
          </Button>
        </form>
      )}
    </AuthCard>
  );
}
