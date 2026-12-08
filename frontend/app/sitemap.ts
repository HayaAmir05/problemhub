import type { MetadataRoute } from "next";
import { cacheLife, cacheTag } from "next/cache";
import { connection } from "next/server";

import { apiFetch } from "@/lib/api";
import { absoluteUrl } from "@/lib/seo";

interface SitemapData {
  problems: { slug: string; updated_at: string }[];
  projects: { slug: string; updated_at: string }[];
  students: { username: string; updated_at: string }[];
}

/** GET /sitemap-data (non-hidden items only), cached for 10 minutes. */
async function getSitemapData(): Promise<SitemapData> {
  "use cache";
  cacheLife({ revalidate: 600, expire: 3600 });
  cacheTag("sitemap");
  return apiFetch<SitemapData>("/sitemap-data");
}

/** sitemap.xml: static pages + every public problem, project and student profile. */
export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  await connection(); // built per request (data lives in the API, not available at build time)
  const pages: MetadataRoute.Sitemap = [
    { url: absoluteUrl("/"), changeFrequency: "daily", priority: 1 },
    { url: absoluteUrl("/problems"), changeFrequency: "hourly", priority: 0.9 },
  ];
  let data: SitemapData;
  try {
    data = await getSitemapData();
  } catch {
    return pages; // API down: still serve a valid (smaller) sitemap
  }
  return [
    ...pages,
    ...data.problems.map((p) => ({
      url: absoluteUrl(`/problems/${p.slug}`),
      lastModified: p.updated_at,
      changeFrequency: "weekly" as const,
      priority: 0.8,
    })),
    ...data.projects.map((p) => ({
      url: absoluteUrl(`/projects/${p.slug}`),
      lastModified: p.updated_at,
      changeFrequency: "monthly" as const,
      priority: 0.7,
    })),
    ...data.students.map((s) => ({
      url: absoluteUrl(`/students/${s.username}`),
      lastModified: s.updated_at,
      changeFrequency: "monthly" as const,
      priority: 0.5,
    })),
  ];
}
