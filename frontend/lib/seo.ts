/** SEO helpers shared by metadata, JSON-LD, sitemap.xml and robots.txt. */

export const SITE_NAME = "ProblemHub";
export const SITE_URL = (process.env.NEXT_PUBLIC_SITE_URL ?? "http://localhost:3000").replace(/\/+$/, "");

/** Absolute URL for a site path ("/problems/x" -> "https://site/problems/x"). */
export function absoluteUrl(path: string): string {
  return `${SITE_URL}${path.startsWith("/") ? path : `/${path}`}`;
}

/** One-line description for meta tags: collapse whitespace, cut at a word boundary. */
export function metaDescription(text: string, max = 160): string {
  const flat = text.replace(/\s+/g, " ").trim();
  if (flat.length <= max) return flat;
  const cut = flat.slice(0, max - 1);
  return `${cut.slice(0, Math.max(cut.lastIndexOf(" "), max / 2))}…`;
}

/**
 * Serialize JSON-LD so it can never break out of its <script> tag, even with hostile user text
 * (e.g. a title containing "</script><script>..."). JSON.stringify alone is NOT safe here.
 * We escape <, >, & and the JS line separators U+2028/U+2029 as JSON unicode escapes:
 * the result is still the same JSON value, but contains no HTML-significant characters.
 */
const LS = String.fromCharCode(0x2028); // JS line separator
const PS = String.fromCharCode(0x2029); // JS paragraph separator
const UNSAFE = new RegExp(`[<>&${LS}${PS}]`, "g");

const BACKSLASH = String.fromCharCode(92);

/** Turns "<" into backslash + "u003c" etc. (a JSON unicode escape: backslash, "u", 4 hex digits). */
const toUnicodeEscape = (ch: string) =>
  `${BACKSLASH}u${ch.charCodeAt(0).toString(16).padStart(4, "0")}`;

export function serializeJsonLd(data: object): string {
  return JSON.stringify(data).replace(UNSAFE, toUnicodeEscape);
}
