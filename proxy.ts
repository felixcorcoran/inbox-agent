import { getSessionCookie } from "better-auth/cookies";
import { NextResponse, type NextRequest } from "next/server";

/**
 * Sends people without a session to the sign-in page before rendering the app.
 *
 * This only looks at the cookie, so it is a convenience, not the security
 * boundary: FastAPI checks a signed token and the membership on every request.
 */
export function proxy(request: NextRequest) {
  if (getSessionCookie(request)) return NextResponse.next();

  const signIn = new URL("/entrar", request.url);
  signIn.searchParams.set(
    "next",
    request.nextUrl.pathname + request.nextUrl.search,
  );
  return NextResponse.redirect(signIn);
}

export const config = {
  matcher: ["/app/:path*"],
};
