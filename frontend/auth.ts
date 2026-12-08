import NextAuth, { type NextAuthConfig } from "next-auth";
import type { Account } from "next-auth";
import Credentials from "next-auth/providers/credentials";
import Google from "next-auth/providers/google";

import { apiFetch, currentClientIp } from "@/lib/api";
import { getAuthMode, sessionMaxAgeSeconds, isHttpsSite } from "@/lib/auth-config";
import { mockLoginSchema, mockSubject, signMockGoogleIdToken } from "@/lib/mock-google";
import type { AuthResponse, Me } from "@/lib/types";

/**
 * Auth.js v5 configuration.
 *
 * 1. User signs in with Google (or the dev "mock Google" form when AUTH_MODE=mock).
 * 2. `signIn` callback sends the Google ID token to FastAPI `POST /auth/google`,
 *    which verifies it and returns OUR app JWT. If the backend says no, sign-in is denied.
 * 3. The app JWT is stored inside the encrypted, httpOnly Auth.js session cookie.
 *    It is NOT exposed to browser JavaScript (see `session` callback); server code reads it
 *    with `getAccessToken()` from `lib/session.ts`.
 */

// Hand-off from `signIn` to `jwt` callback within the same request (same `account` object).
const backendLogins = new WeakMap<Account, AuthResponse>();

const EXPIRY_SKEW_MS = 30_000;

function buildConfig(): NextAuthConfig {
  const mode = getAuthMode();

  const providers: NextAuthConfig["providers"] =
    mode === "google"
      ? [
          Google({
            clientId: process.env.AUTH_GOOGLE_ID,
            clientSecret: process.env.AUTH_GOOGLE_SECRET,
            authorization: { params: { prompt: "select_account" } },
          }),
        ]
      : [
          Credentials({
            id: "mock-google",
            name: "Mock Google (dev only)",
            credentials: { email: {}, name: {} },
            async authorize(raw) {
              const parsed = mockLoginSchema.safeParse(raw);
              if (!parsed.success) return null;
              return {
                id: mockSubject(parsed.data.email),
                email: parsed.data.email,
                name: parsed.data.name,
                idToken: await signMockGoogleIdToken(parsed.data),
              };
            },
          }),
        ];

  return {
    providers,
    secret: process.env.AUTH_SECRET,
    trustHost: process.env.AUTH_TRUST_HOST === "true",
    useSecureCookies: isHttpsSite(),
    session: { strategy: "jwt", maxAge: sessionMaxAgeSeconds() },
    pages: { signIn: "/login", error: "/login" },
    callbacks: {
      async signIn({ user, account }) {
        if (!account) return false;
        const idToken = account.provider === "google" ? account.id_token : user.idToken;
        if (!idToken) return false;
        try {
          const login = await apiFetch<AuthResponse>("/auth/google", {
            method: "POST",
            body: { id_token: idToken },
            clientIp: await currentClientIp(),
          });
          backendLogins.set(account, login);
          return true;
        } catch (err) {
          console.warn("auth: backend rejected sign-in", err instanceof Error ? err.message : err);
          return false; // -> /login?error=AccessDenied
        }
      },

      async jwt({ token, account, trigger }) {
        // First request after sign-in: store the backend session in the Auth.js JWT.
        if (account) {
          const login = backendLogins.get(account);
          if (!login) return null;
          backendLogins.delete(account);
          return {
            sub: login.user.id,
            name: login.user.name,
            picture: login.user.avatar_url,
            role: login.user.role,
            accessToken: login.access_token,
            accessTokenExpires: Date.now() + login.expires_in * 1000,
          };
        }

        // Backend token expired -> end the session (user signs in again).
        if (!token.accessToken || Date.now() > (token.accessTokenExpires ?? 0) - EXPIRY_SKEW_MS) {
          return null;
        }

        // `update()` after onboarding etc.: re-read the user from the backend.
        // We never trust data sent from the client for this.
        if (trigger === "update") {
          try {
            const me = await apiFetch<Me>("/me", { token: token.accessToken });
            return { ...token, name: me.name, picture: me.avatar_url, role: me.role };
          } catch {
            return null;
          }
        }
        return token;
      },

      session({ session, token }) {
        // Only display info goes to the browser — no access token, no email.
        session.user = {
          ...session.user,
          id: token.sub ?? "",
          name: token.name ?? "",
          image: token.picture ?? null,
          email: "",
          role: token.role ?? null,
        };
        return session;
      },
    },
  };
}

// Lazy init: env is read per request, so the same Docker image works in mock or google mode.
export const { handlers, auth, signIn, signOut, unstable_update } = NextAuth(() => buildConfig());
