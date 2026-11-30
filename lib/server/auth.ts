import "server-only";
import { betterAuth } from "better-auth";
import { nextCookies } from "better-auth/next-js";
import { anonymous, jwt } from "better-auth/plugins";
import { PostgresDialect } from "kysely";

import { LOCALE_COOKIE, defineCopy, pickLocale } from "@/lib/i18n/locale";

import { pool } from "./db";
import { sendEmail } from "./email";

/** Must match JWT_ISSUER / JWT_AUDIENCE in backend/inbox_api/auth.py. */
export const JWT_ISSUER = "inbox-agent";
export const JWT_AUDIENCE = "inbox-api";

// In the language the person was using when they asked (decisión 0018).
const emails = defineCopy({
  es: {
    reset: (url: string) => ({
      subject: "Cambia tu contraseña de inbox-agent",
      text: `Para elegir una contraseña nueva, abre este enlace:\n\n${url}\n\nSi no lo has pedido tú, ignora este correo.`,
    }),
    verify: (url: string) => ({
      subject: "Confirma tu email en inbox-agent",
      text: `Para confirmar tu email y entrar, abre este enlace:\n\n${url}\n\nSi no te has registrado tú, ignora este correo.`,
    }),
  },
  en: {
    reset: (url: string) => ({
      subject: "Reset your inbox-agent password",
      text: `To choose a new password, open this link:\n\n${url}\n\nIf you did not ask for this, ignore this email.`,
    }),
    verify: (url: string) => ({
      subject: "Confirm your email for inbox-agent",
      text: `To confirm your email and sign in, open this link:\n\n${url}\n\nIf you did not sign up, ignore this email.`,
    }),
  },
});

function localeOf(request: Request | undefined) {
  const cookie = request?.headers
    .get("cookie")
    ?.split(";")
    .map((part) => part.trim().split("="))
    .find(([name]) => name === LOCALE_COOKIE)?.[1];
  return pickLocale(cookie, request?.headers.get("accept-language") ?? null);
}

const requireEmailVerification =
  process.env.AUTH_REQUIRE_EMAIL_VERIFICATION !== "false";

export const auth = betterAuth({
  appName: "inbox-agent",
  // Tables live in their own schema; FastAPI owns everything else (decisión 0003).
  // Alembic creates them (migration 0002), never this library at runtime.
  database: {
    dialect: new PostgresDialect({ pool }),
    type: "postgres",
    schemaName: "auth",
  },
  rateLimit: {
    // On by default in production. End-to-end tests sign up many people from
    // one address, so they turn it off.
    enabled: process.env.AUTH_RATE_LIMIT !== "false",
  },
  // BETTER_AUTH_URL is trusted already. On Vercel, also the production
  // domain and this deployment's own address, which Vercel sets itself, so a
  // stale BETTER_AUTH_URL cannot lock everyone out of signing up.
  trustedOrigins: [
    process.env.VERCEL_PROJECT_PRODUCTION_URL,
    process.env.VERCEL_URL,
  ]
    .filter(Boolean)
    .map((host) => `https://${host}`),
  emailAndPassword: {
    enabled: true,
    minPasswordLength: 10,
    requireEmailVerification,
    sendResetPassword: async ({ user, url }, request) => {
      const t = emails[localeOf(request)];
      await sendEmail({ to: user.email, ...t.reset(url) });
    },
  },
  emailVerification: {
    sendOnSignUp: requireEmailVerification,
    autoSignInAfterVerification: true,
    sendVerificationEmail: async ({ user, url }, request) => {
      const t = emails[localeOf(request)];
      await sendEmail({ to: user.email, ...t.verify(url) });
    },
  },
  plugins: [
    jwt({
      jwt: {
        issuer: JWT_ISSUER,
        audience: JWT_AUDIENCE,
        expirationTime: "5m",
        // Only who you are. Which businesses you belong to is FastAPI's to
        // decide on every request (decisión 0014).
        definePayload: ({ user }) => ({
          email: user.email,
          name: user.name,
          is_anonymous: user.isAnonymous === true,
        }),
      },
    }),
    // Demo visitors get an anonymous user: no sign-up to try it (decisión 0012).
    anonymous({ generateName: () => "Visitante de la demo" }),
    // Lets server actions set the session cookie; must be the last plugin.
    nextCookies(),
  ],
});
