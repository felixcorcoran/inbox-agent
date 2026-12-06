import { getSessionCookie } from "better-auth/cookies";
import { NextResponse, type NextRequest } from "next/server";

import { LOCALE_COOKIE, pickLocale, type Locale } from "@/lib/i18n/locale";

export async function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;

  // /en/demo or /es: a link that chooses the language. Remember it and drop
  // the prefix, so every address stays the same in both languages.
  const prefix = /^\/(es|en)(?=\/|$)/.exec(pathname);
  if (prefix) {
    const url = request.nextUrl.clone();
    url.pathname = pathname.slice(prefix[0].length) || "/";
    const response = NextResponse.redirect(url);
    response.cookies.set(LOCALE_COOKIE, prefix[1]!, {
      path: "/",
      maxAge: 60 * 60 * 24 * 365,
      sameSite: "lax",
    });
    return response;
  }

  if (pathname.startsWith("/app")) {
    const signIn = requireSession(request);
    if (signIn) return signIn;
  }
  const response = inLocale(
    request,
    pickLocale(
      request.cookies.get(LOCALE_COOKIE)?.value,
      request.headers.get("accept-language"),
    ),
  );
  if (pathname.startsWith("/w/")) await limitFraming(request, response);
  // Every other page, the app above all, may only be framed by this app:
  // another site cannot hide an "Approve and send" under its own buttons.
  else
    response.headers.set("Content-Security-Policy", "frame-ancestors 'self'");
  return response;
}

/** Serves the page from the hidden /[lang] segment; the address does not change. */
function inLocale(request: NextRequest, locale: Locale) {
  const url = request.nextUrl.clone();
  url.pathname = `/${locale}${request.nextUrl.pathname}`;
  const response = NextResponse.rewrite(url);
  // The same address answers in two languages.
  response.headers.set("Vary", "Cookie, Accept-Language");
  return response;
}

/**
 * Sends people without a session to the sign-in page before rendering the app.
 *
 * This only looks at the cookie, so it is a convenience, not the security
 * boundary: FastAPI checks a signed token and the membership on every request.
 */
function requireSession(request: NextRequest) {
  if (getSessionCookie(request)) return null;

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
async function limitFraming(request: NextRequest, response: NextResponse) {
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

  response.headers.set(
    "Content-Security-Policy",
    `frame-ancestors 'self' ${allowed.join(" ")}`.trim(),
  );
}

export const config = {
  // Every page; not the API, Next's own files, or files such as widget.js.
  matcher: ["/((?!api/|_next/|.*\\.).*)"],
};
