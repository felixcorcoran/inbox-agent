import { anonymousClient, jwtClient } from "better-auth/client/plugins";
import { createAuthClient } from "better-auth/react";

export const authClient = createAuthClient({
  plugins: [jwtClient(), anonymousClient()],
});

export const TOO_MANY_ATTEMPTS =
  "Demasiados intentos seguidos. Espera un minuto y vuelve a probar.";

/**
 * Where to go after signing in. Only same-site paths are accepted, so a link
 * cannot send someone to another website after they type their password.
 */
export function safeNext(next: string | null, fallback = "/app"): string {
  if (!next || !next.startsWith("/") || next.startsWith("//")) return fallback;
  return next;
}
