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
    exists: "Ya hay una cuenta con este email. Entra con ella.",
    tooShort: "La contraseña tiene que tener al menos 10 caracteres.",
    badEmail: "Revisa el email: no parece válido.",
    failed: "No se ha podido crear la cuenta. Inténtalo de nuevo.",
    checkEmail: "Revisa tu email",
    sentBefore: "Te hemos enviado un enlace a",
    sentAfter: "Ábrelo para confirmar tu email y entrar.",
    title: "Crea tu cuenta",
    haveAccount: "¿Ya tienes cuenta?",
    signIn: "Entra",
    name: "Tu nombre",
    email: "Email",
    password: "Contraseña",
    passwordHint: "Al menos 10 caracteres.",
    creating: "Creando la cuenta…",
    create: "Crear cuenta",
  },
  en: {
    exists: "There is already an account with this email. Sign in with it.",
    tooShort: "The password needs at least 10 characters.",
    badEmail: "Check the email: it does not look valid.",
    failed: "The account could not be created. Please try again.",
    checkEmail: "Check your email",
    sentBefore: "We have sent a link to",
    sentAfter: "Open it to confirm your email and sign in.",
    title: "Create your account",
    haveAccount: "Already have an account?",
    signIn: "Sign in",
    name: "Your name",
    email: "Email",
    password: "Password",
    passwordHint: "At least 10 characters.",
    creating: "Creating the account…",
    create: "Create account",
  },
});

export function SignUpForm() {
  const router = useRouter();
  const locale = useLocale();
  const t = copy[locale];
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
          ? TOO_MANY_ATTEMPTS[locale]
          : error.code === "USER_ALREADY_EXISTS" ||
              error.code === "USER_ALREADY_EXISTS_USE_ANOTHER_EMAIL"
            ? t.exists
            : error.code === "PASSWORD_TOO_SHORT"
              ? t.tooShort
              : error.code === "INVALID_EMAIL"
                ? t.badEmail
                : t.failed,
      );
      return;
    }
    // With email verification on, there is no session until the link is opened.
    if (data && "token" in data && data.token) router.push(next);
    else setSentTo(email);
  }

  if (sentTo) {
    return (
      <AuthCard title={t.checkEmail}>
        <Notice tone="success">
          {t.sentBefore} <strong>{sentTo}</strong>. {t.sentAfter}
        </Notice>
      </AuthCard>
    );
  }

  return (
    <AuthCard
      title={t.title}
      footer={
        <>
          {t.haveAccount}{" "}
          <Link
            className="underline"
            href={`/entrar?next=${encodeURIComponent(next)}`}
          >
            {t.signIn}
          </Link>
        </>
      }
    >
      <form onSubmit={submit} className="flex flex-col gap-4" noValidate>
        <TextField
          label={t.name}
          name="name"
          autoComplete="name"
          required
          maxLength={80}
        />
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
          autoComplete="new-password"
          required
          minLength={10}
          hint={t.passwordHint}
        />
        {error && <Notice tone="error">{error}</Notice>}
        <Button type="submit" disabled={pending}>
          {pending ? t.creating : t.create}
        </Button>
      </form>
    </AuthCard>
  );
}
