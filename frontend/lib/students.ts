import "server-only";

import { cacheLife, cacheTag } from "next/cache";

import { ApiError, apiFetch } from "@/lib/api";
import type { PublicStudent } from "@/lib/types";

export function studentTag(username: string): string {
  return `student:${username.toLowerCase()}`;
}

/**
 * Public student profile, cached for 60 s ("ISR 60s" in the spec, Next 16 style).
 * The settings server action calls `updateTag(studentTag(...))` so owners see edits instantly.
 */
export async function getStudent(username: string): Promise<PublicStudent | null> {
  "use cache";
  cacheLife({ revalidate: 60, expire: 3600 });
  cacheTag(studentTag(username));

  if (!/^[A-Za-z0-9_]{3,30}$/.test(username)) return null;
  try {
    return await apiFetch<PublicStudent>(`/students/${encodeURIComponent(username)}`);
  } catch (error) {
    if (error instanceof ApiError && (error.status === 404 || error.status === 422)) return null;
    throw error;
  }
}
