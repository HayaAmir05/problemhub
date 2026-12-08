import "server-only";

import { createHash } from "node:crypto";

import { SignJWT } from "jose";
import { z } from "zod";

import { MOCK_GOOGLE_AUDIENCE, MOCK_GOOGLE_ISSUER } from "@/lib/auth-config";

/**
 * DEV ONLY (AUTH_MODE=mock): produce an ID token shaped exactly like Google's
 * (iss, aud, sub, email, email_verified, name, iat, exp) but signed with MOCK_GOOGLE_SECRET.
 * The backend verifies it with the same checks it uses for real Google tokens.
 */

export const mockLoginSchema = z.object({
  email: z.email().max(254).transform((e) => e.trim().toLowerCase()),
  name: z.string().trim().min(1).max(100),
});

export type MockLogin = z.infer<typeof mockLoginSchema>;

export function mockSubject(email: string): string {
  // Stable per email, so logging in again with the same email = same account.
  return "mock-" + createHash("sha256").update(email).digest("hex").slice(0, 24);
}

export async function signMockGoogleIdToken({ email, name }: MockLogin): Promise<string> {
  const secret = new TextEncoder().encode(process.env.MOCK_GOOGLE_SECRET);
  return new SignJWT({ email, email_verified: true, name })
    .setProtectedHeader({ alg: "HS256", typ: "JWT" })
    .setSubject(mockSubject(email))
    .setIssuer(MOCK_GOOGLE_ISSUER)
    .setAudience(MOCK_GOOGLE_AUDIENCE)
    .setIssuedAt()
    .setExpirationTime("5m")
    .sign(secret);
}
