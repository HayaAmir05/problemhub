import "server-only";

import { cacheLife, cacheTag } from "next/cache";

import { ApiError, apiFetch } from "@/lib/api";
import type { Category, Page, ProblemDetail, ProblemListItem } from "@/lib/types";

/**
 * Cached public reads (no user token). Write actions call `updateTag(...)` with these tags so
 * the author sees changes immediately; everyone else gets fresh data within 60 s.
 */

export const PROBLEMS_TAG = "problems";
export const CATEGORIES_TAG = "categories";
export const problemTag = (slug: string) => `problem:${slug}`;

const SLUG_RE = /^[a-z0-9-]{1,80}$/;

export async function getCategories(): Promise<Category[]> {
  "use cache";
  cacheLife("hours"); // seeded data, practically never changes
  cacheTag(CATEGORIES_TAG);
  return apiFetch<Category[]>("/categories");
}

export async function getProblem(slug: string): Promise<ProblemDetail | null> {
  "use cache";
  cacheLife({ revalidate: 60, expire: 3600 });
  cacheTag(problemTag(slug));
  if (!SLUG_RE.test(slug)) return null;
  try {
    return await apiFetch<ProblemDetail>(`/problems/${slug}`);
  } catch (error) {
    if (error instanceof ApiError && (error.status === 404 || error.status === 422)) return null;
    throw error;
  }
}

export interface ProblemQuery {
  page: number;
  category?: string;
  q?: string;
  complexity?: string;
  sort?: string;
}

export async function getProblems(params: ProblemQuery): Promise<Page<ProblemListItem>> {
  "use cache";
  cacheLife({ revalidate: 60, expire: 3600 });
  cacheTag(PROBLEMS_TAG);
  const query = new URLSearchParams({ page: String(params.page), page_size: "12" });
  if (params.category) query.set("category", params.category);
  if (params.q) query.set("q", params.q);
  if (params.complexity) query.set("complexity", params.complexity);
  if (params.sort) query.set("sort", params.sort);
  return apiFetch<Page<ProblemListItem>>(`/problems?${query}`);
}
