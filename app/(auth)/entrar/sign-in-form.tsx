"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState, type FormEvent } from "react";

import { AuthCard, Button, Notice, TextField } from "@/components/ui";
import { TOO_MANY_ATTEMPTS, authClient, safeNext } from "@/lib/auth-client";

export function SignInForm() {
  const router = useRouter();
  const next = safeNext(useSearchParams().get("next"));
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setPending(true);
    setError(null);
    const { error } = await authClient.signIn.email({
      email: String(form.get("email")),
      password: String(form.get("password")),
      callbackURL: next,
    });
    setPending(false);
    if (error) {
      setError(
        error.status === 429
          ? TOO_MANY_ATTEMPTS
          : error.status === 403
            ? "Confirma tu email antes de entrar: te hemos enviado otro enlace."
            : "El email o la contraseña no son correctos.",
      );
      return;
    }
    router.push(next);
  }

  return (
    <AuthCard
      title="Entra"
      footer={
        <>
          ¿Aún no tienes cuenta?{" "}
          <Link
            className="underline"
            href={`/registro?next=${encodeURIComponent(next)}`}
          >
            Créala
          </Link>
        </>
      }
    >
      <form onSubmit={submit} className="flex flex-col gap-4" noValidate>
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
          autoComplete="current-password"
          required
        />
        {error && <Notice tone="error">{error}</Notice>}
        <Button type="submit" disabled={pending}>
          {pending ? "Entrando…" : "Entrar"}
        </Button>
        <Link href="/recuperar" className="text-sm underline">
          ¿Has olvidado la contraseña?
        </Link>
      </form>
    </AuthCard>
  );
}
