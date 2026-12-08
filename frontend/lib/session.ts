import "server-only";

import { getToken } from "next-auth/jwt";
import { headers } from "next/headers";
import { connection } from "next/server";

import { auth } from "@/auth";
import { isHttpsSite } from "@/lib/auth-config";

/**
 * Current session for server components. Always use this instead of calling `auth()` directly:
 * `connection()` marks the render as request-time, which Next 16 requires because Auth.js
 * uses crypto randomness internally (otherwise: "blocking-prerender-crypto" error).
 */
export async function getSession() {
  await connection();
  return auth();
}

/**
 * The backend app JWT for the current request, read from the encrypted session cookie.
 * Server-side only (server components / server actions). Returns null if signed out or expired.
 */
export async function getAccessToken(): Promise<string | null> {
  const token = await getToken({
    req: { headers: await headers() },
    secret: process.env.AUTH_SECRET,
    secureCookie: isHttpsSite(),
  });
  if (!token?.accessToken || Date.now() > (token.accessTokenExpires ?? 0)) return null;
  return token.accessToken;
}
