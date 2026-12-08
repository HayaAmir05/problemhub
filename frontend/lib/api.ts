import "server-only";

/**
 * Typed fetch wrapper for calling the FastAPI backend from the Next.js server
 * (server components, server actions, Auth.js callbacks). The app JWT never reaches the browser.
 */

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly detail: string,
  ) {
    super(`API ${status}: ${detail}`);
    this.name = "ApiError";
  }
}

// Inside Docker the Next server reaches the backend by service name; outside, via localhost.
const API_BASE =
  process.env.API_URL_INTERNAL ?? process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";

interface ApiOptions {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  token?: string | null;
  /** End-user IP, forwarded so per-IP rate limits apply per user, not to this server. */
  clientIp?: string | null;
}

export async function apiFetch<T>(path: string, options: ApiOptions = {}): Promise<T> {
  const { method = "GET", body, token, clientIp } = options;
  const res = await fetch(`${API_BASE}${path}`, {
    method,
    headers: {
      Accept: "application/json",
      ...(body !== undefined && { "Content-Type": "application/json" }),
      ...(token && { Authorization: `Bearer ${token}` }),
      ...(clientIp && { "X-Forwarded-For": clientIp }),
    },
    body: body !== undefined ? JSON.stringify(body) : undefined,
    signal: AbortSignal.timeout(10_000),
  });

  if (!res.ok) {
    let detail = res.statusText || "Request failed";
    try {
      const data: unknown = await res.json();
      if (data && typeof data === "object" && "detail" in data && typeof data.detail === "string") {
        detail = data.detail;
      }
    } catch {
      // non-JSON error body; keep statusText
    }
    throw new ApiError(res.status, detail);
  }
  return (res.status === 204 ? undefined : await res.json()) as T;
}

/** Best-effort client IP of the current request (first X-Forwarded-For hop, set by Next/Caddy). */
export async function currentClientIp(): Promise<string | null> {
  try {
    const { headers } = await import("next/headers");
    const h = await headers();
    const first = (h.get("x-forwarded-for") ?? "").split(",")[0]?.trim();
    const ip = first || h.get("x-real-ip") || "";
    return /^[0-9a-fA-F:.]{3,45}$/.test(ip) ? ip : null;
  } catch {
    return null; // not in a request scope
  }
}
