import "server-only";

/**
 * Auth settings read from env at REQUEST time (never baked in at build time).
 * Switching mock -> real Google = set AUTH_MODE=google + AUTH_GOOGLE_ID/SECRET. No code change.
 */

export type AuthMode = "google" | "mock";

// Must match backend/app/core/config.py
export const MOCK_GOOGLE_AUDIENCE = "problemhub-mock-client";
export const MOCK_GOOGLE_ISSUER = "https://mock-google.problemhub.local";

export function getAuthMode(): AuthMode {
  // Fail safe: anything other than an explicit "mock" means real Google.
  const mode: AuthMode = process.env.AUTH_MODE === "mock" ? "mock" : "google";

  if (mode === "mock") {
    if (process.env.ENVIRONMENT === "production") {
      throw new Error("AUTH_MODE=mock is not allowed when ENVIRONMENT=production");
    }
    if ((process.env.MOCK_GOOGLE_SECRET ?? "").length < 32) {
      throw new Error("AUTH_MODE=mock requires MOCK_GOOGLE_SECRET (>= 32 chars)");
    }
  } else if (!process.env.AUTH_GOOGLE_ID || !process.env.AUTH_GOOGLE_SECRET) {
    throw new Error("AUTH_MODE=google requires AUTH_GOOGLE_ID and AUTH_GOOGLE_SECRET");
  }
  return mode;
}

/** Session length matches the backend JWT lifetime. */
export function sessionMaxAgeSeconds(): number {
  const minutes = Number(process.env.JWT_EXPIRE_MINUTES ?? 60);
  return Number.isFinite(minutes) && minutes > 0 ? minutes * 60 : 3600;
}

/** Cookies are `Secure` (and `__Secure-` prefixed) whenever the site runs on https. */
export function isHttpsSite(): boolean {
  return (process.env.AUTH_URL ?? "").startsWith("https://");
}

/** Only allow same-site relative paths as post-login redirect targets (no open redirects). */
export function safeCallbackUrl(value: unknown, fallback = "/dashboard"): string {
  if (typeof value !== "string") return fallback;
  if (!value.startsWith("/") || value.startsWith("//") || value.startsWith("/\\")) return fallback;
  return value;
}
