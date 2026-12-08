import { type NextFetchEvent, type NextRequest, NextResponse } from "next/server";

import { auth } from "@/auth";
import { PAGE_SECURITY_HEADERS } from "@/lib/security-headers";

/**
 * Route protection (Next 16 "proxy", formerly middleware). This is an optimistic UX check only:
 * the backend enforces real authorization on every API call.
 */

const PROTECTED = [
  /^\/dashboard(\/|$)/,
  /^\/settings(\/|$)/,
  /^\/onboarding(\/|$)/,
  /^\/problems\/new$/,
  /^\/problems\/[^/]+\/(edit|showcase)$/,
  /^\/projects\/[^/]+\/edit$/,
];

const authProxy = auth((req) => {
  const { pathname, search } = req.nextUrl;
  const user = req.auth?.user;
  const redirectTo = (path: string) => NextResponse.redirect(new URL(path, req.nextUrl.origin));

  if (!user) {
    if (PROTECTED.some((re) => re.test(pathname))) {
      const login = new URL("/login", req.nextUrl.origin);
      login.searchParams.set("callbackUrl", pathname + search);
      return NextResponse.redirect(login);
    }
    return NextResponse.next();
  }

  // Signed in but no role yet -> must finish onboarding first.
  if (!user.role && pathname !== "/onboarding") return redirectTo("/onboarding");
  if (user.role && (pathname === "/onboarding" || pathname === "/login")) {
    return redirectTo("/dashboard");
  }
  return NextResponse.next();
});

/**
 * Next.js requires `proxy` to be a real function. With Auth.js lazy config (`NextAuth(() => ...)`),
 * `auth(callback)` actually returns a Promise of the handler (the types don't show this),
 * so we await it here.
 */
type ProxyHandler = (req: NextRequest, ev: NextFetchEvent) => Promise<Response | undefined>;

export async function proxy(req: NextRequest, ev: NextFetchEvent) {
  const handler = (await (authProxy as unknown as Promise<ProxyHandler>)) as ProxyHandler;
  const res = (await handler(req, ev)) ?? NextResponse.next();
  // CSP + security headers on every page response (including redirects).
  for (const { key, value } of PAGE_SECURITY_HEADERS) res.headers.set(key, value);
  return res;
}

export const config = {
  // Everything except API routes, Next internals and static files.
  matcher: ["/((?!api|_next/static|_next/image|favicon.ico|.*\\.[\\w]+$).*)"],
};
