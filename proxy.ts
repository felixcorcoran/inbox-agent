import { getSessionCookie } from "better-auth/cookies";
import { NextResponse, type NextRequest } from "next/server";

export function proxy(request: NextRequest) {
  if (request.nextUrl.pathname.startsWith("/w/")) return widgetFrame(request);
  return requireSession(request);
}

/**
 * Sends people without a session to the sign-in page before rendering the app.
 *
 * This only looks at the cookie, so it is a convenience, not the security
 * boundary: FastAPI checks a signed token and the membership on every request.
 */
function requireSession(request: NextRequest) {
  if (getSessionCookie(request)) return NextResponse.next();

  const signIn = new URL("/entrar", request.url);
  signIn.searchParams.set(
    "next",
    request.nextUrl.pathname + request.nextUrl.search,
  );
  return NextResponse.redirect(signIn);
}

/**
 * The chat page may only be framed by the sites its business allowed, plus
 * this app itself (for the settings preview and the demo). If the list cannot
 * be read, only this app may frame it: failing closed.
 */
async function widgetFrame(request: NextRequest) {
  const key = request.nextUrl.pathname.split("/")[2] ?? "";
  let allowed: string[] = [];
  if (/^w_[A-Za-z0-9_-]{20,100}$/.test(key)) {
    try {
      const apiOrigin = process.env.INBOX_API_ORIGIN ?? request.nextUrl.origin;
      const response = await fetch(`${apiOrigin}/api/v1/widget/${key}`, {
        signal: AbortSignal.timeout(3000),
        cache: "no-store",
      });
      if (response.ok) {
        const body = (await response.json()) as { allowed_origins: string[] };
        allowed = body.allowed_origins.filter((origin) =>
          /^https?:\/\/[a-z0-9.-]+(:\d+)?$/i.test(origin),
        );
      }
    } catch {
      // Fall through with no extra origins.
    }
  }

  const response = NextResponse.next();
  response.headers.set(
    "Content-Security-Policy",
    `frame-ancestors 'self' ${allowed.join(" ")}`.trim(),
  );
  return response;
}

export const config = {
  matcher: ["/app/:path*", "/w/:key*"],
};
