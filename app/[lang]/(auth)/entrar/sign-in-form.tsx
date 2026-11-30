"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState, type FormEvent } from "react";

import { AuthCard, Button, Notice, TextField } from "@/components/ui";
import { TOO_MANY_ATTEMPTS, authClient, safeNext } from "@/lib/auth-client";
import { useLocale } from "@/lib/i18n/client";
import { defineCopy } from "@/lib/i18n/locale";

const copy = defineCopy({
  es: {
    unverified:
      "Confirma tu email antes de entrar: te hemos enviado otro enlace.",
    wrong: "El email o la contraseña no son correctos.",
    title: "Entra",
    noAccount: "¿Aún no tienes cuenta?",
    createIt: "Créala",
    email: "Email",
    password: "Contraseña",
    signingIn: "Entrando…",
    signIn: "Entrar",
    forgot: "¿Has olvidado la contraseña?",
  },
  en: {
    unverified:
      "Confirm your email before signing in: we have sent you another link.",
    wrong: "The email or the password is not right.",
    title: "Sign in",
    noAccount: "No account yet?",
    createIt: "Create one",
    email: "Email",
    password: "Password",
    signingIn: "Signing in…",
    signIn: "Sign in",
    forgot: "Forgot your password?",
  },
});

export function SignInForm() {
  const router = useRouter();
  const locale = useLocale();
  const t = copy[locale];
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
          ? TOO_MANY_ATTEMPTS[locale]
          : error.status === 403
            ? t.unverified
            : t.wrong,
      );
      return;
    }
    router.push(next);
  }

  return (
    <AuthCard
      title={t.title}
      footer={
        <>
          {t.noAccount}{" "}
          <Link
            className="underline"
            href={`/registro?next=${encodeURIComponent(next)}`}
          >
            {t.createIt}
          </Link>
        </>
      }
    >
      <form onSubmit={submit} className="flex flex-col gap-4" noValidate>
        <TextField
          label={t.email}
          name="email"
          type="email"
          autoComplete="email"
          required
        />
        <TextField
          label={t.password}
          name="password"
          type="password"
          autoComplete="current-password"
          required
        />
        {error && <Notice tone="error">{error}</Notice>}
        <Button type="submit" disabled={pending}>
          {pending ? t.signingIn : t.signIn}
        </Button>
        <Link href="/recuperar" className="text-sm underline">
          {t.forgot}
        </Link>
      </form>
    </AuthCard>
  );
}
