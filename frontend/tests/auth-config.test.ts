import { afterEach, describe, expect, it, vi } from "vitest";

import { getAuthMode, safeCallbackUrl, sessionMaxAgeSeconds } from "@/lib/auth-config";

afterEach(() => vi.unstubAllEnvs());

describe("safeCallbackUrl (no open redirects)", () => {
  it.each(["/dashboard", "/problems/x?created=1", "/students/sara"])("allows same-site path %s", (p) => {
    expect(safeCallbackUrl(p)).toBe(p);
  });

  it.each([
    "https://evil.example.com",
    "//evil.example.com",
    "/\\evil.example.com",
    "javascript:alert(1)",
    "",
    undefined,
    42,
  ])("rejects %s", (p) => {
    expect(safeCallbackUrl(p)).toBe("/dashboard");
  });
});

describe("getAuthMode (fail-safe configuration)", () => {
  const secret = "x".repeat(32);

  it("refuses mock login in production", () => {
    vi.stubEnv("AUTH_MODE", "mock");
    vi.stubEnv("ENVIRONMENT", "production");
    vi.stubEnv("MOCK_GOOGLE_SECRET", secret);
    expect(() => getAuthMode()).toThrow(/not allowed/);
  });

  it("requires a strong mock secret", () => {
    vi.stubEnv("AUTH_MODE", "mock");
    vi.stubEnv("ENVIRONMENT", "development");
    vi.stubEnv("MOCK_GOOGLE_SECRET", "short");
    expect(() => getAuthMode()).toThrow(/MOCK_GOOGLE_SECRET/);
  });

  it("treats anything but an explicit 'mock' as real Google (needs credentials)", () => {
    vi.stubEnv("AUTH_MODE", "MOCK");
    vi.stubEnv("AUTH_GOOGLE_ID", "");
    vi.stubEnv("AUTH_GOOGLE_SECRET", "");
    expect(() => getAuthMode()).toThrow(/AUTH_GOOGLE_ID/);
  });

  it("accepts valid mock and google configurations", () => {
    vi.stubEnv("AUTH_MODE", "mock");
    vi.stubEnv("ENVIRONMENT", "staging");
    vi.stubEnv("MOCK_GOOGLE_SECRET", secret);
    expect(getAuthMode()).toBe("mock");
    vi.stubEnv("AUTH_MODE", "google");
    vi.stubEnv("AUTH_GOOGLE_ID", "id");
    vi.stubEnv("AUTH_GOOGLE_SECRET", "secret");
    expect(getAuthMode()).toBe("google");
  });
});

describe("sessionMaxAgeSeconds", () => {
  it("follows JWT_EXPIRE_MINUTES and falls back on bad values", () => {
    vi.stubEnv("JWT_EXPIRE_MINUTES", "30");
    expect(sessionMaxAgeSeconds()).toBe(1800);
    vi.stubEnv("JWT_EXPIRE_MINUTES", "abc");
    expect(sessionMaxAgeSeconds()).toBe(3600);
  });
});
