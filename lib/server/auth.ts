import "server-only";
import { betterAuth } from "better-auth";
import { nextCookies } from "better-auth/next-js";
import { anonymous, jwt } from "better-auth/plugins";
import { PostgresDialect } from "kysely";

import { pool } from "./db";
import { sendEmail } from "./email";

/** Must match JWT_ISSUER / JWT_AUDIENCE in backend/inbox_api/auth.py. */
export const JWT_ISSUER = "inbox-agent";
export const JWT_AUDIENCE = "inbox-api";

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
  trustedOrigins: process.env.VERCEL_URL
    ? [`https://${process.env.VERCEL_URL}`]
    : [],
  emailAndPassword: {
    enabled: true,
    minPasswordLength: 10,
    requireEmailVerification,
    sendResetPassword: async ({ user, url }) => {
      await sendEmail({
        to: user.email,
        subject: "Cambia tu contraseña de inbox-agent",
        text: `Para elegir una contraseña nueva, abre este enlace:\n\n${url}\n\nSi no lo has pedido tú, ignora este correo.`,
      });
    },
  },
  emailVerification: {
    sendOnSignUp: requireEmailVerification,
    autoSignInAfterVerification: true,
    sendVerificationEmail: async ({ user, url }) => {
      await sendEmail({
        to: user.email,
        subject: "Confirma tu email en inbox-agent",
        text: `Para confirmar tu email y entrar, abre este enlace:\n\n${url}\n\nSi no te has registrado tú, ignora este correo.`,
      });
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
