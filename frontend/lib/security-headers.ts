/**
 * Security headers for the frontend (OWASP Secure Headers). Used by proxy.ts (pages) and
 * next.config.ts (route handlers + static files). No imports: next.config.ts loads this file.
 */

type Header = { key: string; value: string };

const isDev = process.env.NODE_ENV === "development";
const isHttps = (process.env.NEXT_PUBLIC_SITE_URL ?? "").startsWith("https://");

/**
 * Content-Security-Policy without nonces (Next 16 "Without Nonces" guide). Nonces would force
 * every page to render dynamically, which breaks our cached public pages (Cache Components/PPR),
 * so inline scripts need 'unsafe-inline'. XSS is still prevented at the source: React escapes all
 * output and no user content is ever rendered as HTML. See docs/DECISIONS.md.
 */
export const CSP = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${isDev ? " 'unsafe-eval'" : ""}`,
  "style-src 'self' 'unsafe-inline'",
  // Project screenshots are https links to any host (validated by the API).
  "img-src 'self' data: blob: https:",
  "font-src 'self'",
  "connect-src 'self'",
  "object-src 'none'",
  "base-uri 'self'",
  // Google sign-in redirects the browser to accounts.google.com.
  "form-action 'self' https://accounts.google.com",
  "frame-ancestors 'none'",
  ...(isHttps ? ["upgrade-insecure-requests"] : []),
].join("; ");

export const BASIC_SECURITY_HEADERS: Header[] = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(), payment=()" },
  { key: "Cross-Origin-Opener-Policy", value: "same-origin" },
  ...(isHttps
    ? [{ key: "Strict-Transport-Security", value: "max-age=31536000; includeSubDomains" }]
    : []),
];

export const PAGE_SECURITY_HEADERS: Header[] = [
  { key: "Content-Security-Policy", value: CSP },
  ...BASIC_SECURITY_HEADERS,
];

/** Route handlers under /api (JSON / redirects only): nothing may load or frame them. */
export const API_SECURITY_HEADERS: Header[] = [
  { key: "Content-Security-Policy", value: "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'" },
  ...BASIC_SECURITY_HEADERS,
];
