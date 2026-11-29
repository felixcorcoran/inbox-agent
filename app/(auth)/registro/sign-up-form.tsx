"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState, type FormEvent } from "react";

import { AuthCard, Button, Notice, TextField } from "@/components/ui";
import { TOO_MANY_ATTEMPTS, authClient, safeNext } from "@/lib/auth-client";

export function SignUpForm() {
  const router = useRouter();
  const next = safeNext(useSearchParams().get("next"));
  const [error, setError] = useState<string | null>(null);
  const [sentTo, setSentTo] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const email = String(form.get("email"));
    setPending(true);
    setError(null);
    const { data, error } = await authClient.signUp.email({
      name: String(form.get("name")).trim(),
      email,
      password: String(form.get("password")),
      callbackURL: next,
    });
    setPending(false);
    if (error) {
      setError(
        error.status === 429
          ? TOO_MANY_ATTEMPTS
          : error.code === "USER_ALREADY_EXISTS" ||
              error.code === "USER_ALREADY_EXISTS_USE_ANOTHER_EMAIL"
            ? "Ya hay una cuenta con este email. Entra con ella."
            : error.code === "PASSWORD_TOO_SHORT"
              ? "La contraseña tiene que tener al menos 10 caracteres."
              : error.code === "INVALID_EMAIL"
                ? "Revisa el email: no parece válido."
                : "No se ha podido crear la cuenta. Inténtalo de nuevo.",
      );
      return;
    }
    // With email verification on, there is no session until the link is opened.
    if (data && "token" in data && data.token) router.push(next);
    else setSentTo(email);
  }

  if (sentTo) {
    return (
      <AuthCard title="Revisa tu email">
        <Notice tone="success">
          Te hemos enviado un enlace a <strong>{sentTo}</strong>. Ábrelo para
          confirmar tu email y entrar.
        </Notice>
      </AuthCard>
    );
  }

  return (
    <AuthCard
      title="Crea tu cuenta"
      footer={
        <>
          ¿Ya tienes cuenta?{" "}
          <Link
            className="underline"
            href={`/entrar?next=${encodeURIComponent(next)}`}
          >
            Entra
          </Link>
        </>
      }
    >
      <form onSubmit={submit} className="flex flex-col gap-4" noValidate>
        <TextField
          label="Tu nombre"
          name="name"
          autoComplete="name"
          required
          maxLength={80}
        />
        <TextField
          label="Email"
          name="email"
          type="email"
          autoComplete="email"
          required
        />
        <TextField
          label="Contraseña"
          name="password"
          type="password"
          autoComplete="new-password"
          required
          minLength={10}
          hint="Al menos 10 caracteres."
        />
        {error && <Notice tone="error">{error}</Notice>}
        <Button type="submit" disabled={pending}>
          {pending ? "Creando la cuenta…" : "Crear cuenta"}
        </Button>
      </form>
    </AuthCard>
  );
}
