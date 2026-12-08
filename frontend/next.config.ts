import type { NextConfig } from "next";

import { API_SECURITY_HEADERS, BASIC_SECURITY_HEADERS } from "./lib/security-headers";

const nextConfig: NextConfig = {
  // Small self-contained server for the Docker image (.next/standalone/server.js).
  output: "standalone",
  poweredByHeader: false,
  images: {
    // Google profile photos (avatar_url is only stored if it is https).
    remotePatterns: [{ protocol: "https", hostname: "lh3.googleusercontent.com" }],
  },
  // Next 16 caching model: data is dynamic by default; public pages opt in with "use cache" + cacheLife.
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  // Pages get CSP + security headers in proxy.ts (lib/security-headers.ts). Setting them here for
  // pages broke immediate cache invalidation (updateTag) in Next 16, see docs/DECISIONS.md.
  // Non-page responses (route handlers, static files) still get the basic headers here.
  async headers() {
    return [
      // Route handlers return JSON or redirects, never pages: deny-all CSP (found by ZAP, 10038).
      { source: "/api", headers: API_SECURITY_HEADERS },
      { source: "/api/:path*", headers: API_SECURITY_HEADERS },
      { source: "/_next/static/:path*", headers: BASIC_SECURITY_HEADERS },
      { source: "/:file(robots.txt|sitemap.xml|favicon.ico)", headers: BASIC_SECURITY_HEADERS },
    ];
  },
};

export default nextConfig;
