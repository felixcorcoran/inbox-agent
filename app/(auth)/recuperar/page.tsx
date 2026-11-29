"use client";

import { useState, type FormEvent } from "react";

import { AuthCard, Button, Notice, TextField } from "@/components/ui";
import { authClient } from "@/lib/auth-client";

export default function ForgotPasswordPage() {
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
    <AuthCard title="Recupera tu contraseña">
      {sent ? (
        <Notice tone="success">
          Si hay una cuenta con ese email, te llegará un enlace para elegir una
          contraseña nueva.
        </Notice>
      ) : (
        <form onSubmit={submit} className="flex flex-col gap-4" noValidate>
          <TextField
            label="Email"
            name="email"
            type="email"
            autoComplete="email"
            required
          />
          <Button type="submit" disabled={pending}>
            {pending ? "Enviando…" : "Enviar enlace"}
          </Button>
        </form>
      )}
    </AuthCard>
  );
}
