import type { MetadataRoute } from "next";

import { absoluteUrl } from "@/lib/seo";

/** robots.txt: public pages are crawlable; private/user-specific areas are not. */
export default function robots(): MetadataRoute.Robots {
  return {
    rules: {
      userAgent: "*",
      allow: "/",
      disallow: [
        "/api/",
        "/dashboard",
        "/settings",
        "/onboarding",
        "/login",
        "/problems/new",
        "/problems/*/edit",
        "/problems/*/showcase",
        "/projects/*/edit",
      ],
    },
    sitemap: absoluteUrl("/sitemap.xml"),
  };
}
