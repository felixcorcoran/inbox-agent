"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState, type FormEvent } from "react";

import { AuthCard, Button, Notice, TextField } from "@/components/ui";
import { authClient } from "@/lib/auth-client";

export function ResetPasswordForm() {
  const params = useSearchParams();
  const token = params.get("token");
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(
    params.get("error") ? "El enlace ha caducado o ya se ha usado." : null,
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
    if (error) setError("El enlace ha caducado o ya se ha usado.");
    else setDone(true);
  }

  return (
    <AuthCard title="Elige una contraseña nueva">
      {done ? (
        <Notice tone="success">
          Contraseña cambiada.{" "}
          <Link href="/entrar" className="underline">
            Entra con ella
          </Link>
          .
        </Notice>
      ) : !token || error ? (
        <Notice tone="error">
          {error ?? "Falta el enlace."}{" "}
          <Link href="/recuperar" className="underline">
            Pide otro
          </Link>
          .
        </Notice>
      ) : (
        <form onSubmit={submit} className="flex flex-col gap-4" noValidate>
          <TextField
            label="Contraseña nueva"
            name="password"
            type="password"
            autoComplete="new-password"
            required
            minLength={10}
            hint="Al menos 10 caracteres."
          />
          <Button type="submit" disabled={pending}>
            {pending ? "Guardando…" : "Guardar"}
          </Button>
        </form>
      )}
    </AuthCard>
  );
}
