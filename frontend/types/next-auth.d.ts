import type { DefaultSession } from "next-auth";

import type { Role } from "@/lib/types";

declare module "next-auth" {
  interface Session {
    user: { id: string; role: Role | null } & DefaultSession["user"];
  }
  interface User {
    /** Mock provider only: the locally signed Google-shaped ID token. */
    idToken?: string;
  }
}

declare module "@auth/core/jwt" {
  interface JWT {
    role?: Role | null;
    /** Backend app JWT. Server-side only. */
    accessToken?: string;
    accessTokenExpires?: number;
  }
}
