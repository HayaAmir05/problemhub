import "server-only";

import { cacheLife, cacheTag } from "next/cache";

import { ApiError, apiFetch } from "@/lib/api";
import type { ProjectDetail } from "@/lib/types";

export const projectTag = (slug: string) => `project:${slug}`;

/** Public project page data, cached 60 s; edits call updateTag(projectTag(slug)). */
export async function getProject(slug: string): Promise<ProjectDetail | null> {
  "use cache";
  cacheLife({ revalidate: 60, expire: 3600 });
  cacheTag(projectTag(slug));
  if (!/^[a-z0-9-]{1,80}$/.test(slug)) return null;
  try {
    return await apiFetch<ProjectDetail>(`/projects/${slug}`);
  } catch (error) {
    if (error instanceof ApiError && (error.status === 404 || error.status === 422)) return null;
    throw error;
  }
}
