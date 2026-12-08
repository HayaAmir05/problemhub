"use server";

import { updateTag } from "next/cache";
import { redirect } from "next/navigation";

import { ApiError, apiFetch } from "@/lib/api";
import { PROBLEMS_TAG, problemTag } from "@/lib/problems";
import { projectTag } from "@/lib/projects";
import { getAccessToken } from "@/lib/session";
import { studentTag } from "@/lib/students";
import type { ProjectDetail } from "@/lib/types";
import { projectSchema } from "@/lib/validation/project";

export type ProjectActionResult = { ok: false; message: string };

const SLUG_RE = /^[a-z0-9-]{1,80}$/;
const EXPIRED = { ok: false, message: "Your session expired. Please sign in again." } as const;

function failure(error: unknown): ProjectActionResult {
  if (error instanceof ApiError) {
    if (error.status === 401) return EXPIRED;
    if (error.status === 403) return { ok: false, message: "You are not allowed to do this." };
    if (error.status === 404) return { ok: false, message: "Not found — it may have been deleted." };
    if (error.status === 409) return { ok: false, message: error.detail };
    if (error.status === 422) return { ok: false, message: "Some fields are invalid. Please check them." };
  }
  return { ok: false, message: "Something went wrong. Please try again." };
}

function refreshCaches(project: ProjectDetail) {
  updateTag(projectTag(project.slug));
  updateTag(problemTag(project.problem.slug));
  updateTag(PROBLEMS_TAG); // project counts in lists
  if (project.student.username) updateTag(studentTag(project.student.username));
}

/** Raw form values in -> validated here with the same schema as the browser. */
export async function createProject(problemSlug: string, input: unknown): Promise<ProjectActionResult> {
  if (!SLUG_RE.test(problemSlug)) return { ok: false, message: "Invalid problem." };
  const parsed = projectSchema.safeParse(input);
  if (!parsed.success) return { ok: false, message: "Please fix the highlighted fields." };
  const token = await getAccessToken();
  if (!token) return EXPIRED;
  let project: ProjectDetail;
  try {
    project = await apiFetch<ProjectDetail>(`/problems/${problemSlug}/projects`, {
      method: "POST",
      body: parsed.data,
      token,
    });
  } catch (error) {
    return failure(error);
  }
  refreshCaches(project);
  redirect(`/projects/${project.slug}?created=1`);
}

export async function updateProject(slug: string, input: unknown): Promise<ProjectActionResult> {
  if (!SLUG_RE.test(slug)) return { ok: false, message: "Invalid project." };
  const parsed = projectSchema.safeParse(input);
  if (!parsed.success) return { ok: false, message: "Please fix the highlighted fields." };
  const token = await getAccessToken();
  if (!token) return EXPIRED;
  let project: ProjectDetail;
  try {
    project = await apiFetch<ProjectDetail>(`/projects/${slug}`, { method: "PUT", body: parsed.data, token });
  } catch (error) {
    return failure(error);
  }
  refreshCaches(project);
  redirect(`/projects/${slug}?updated=1`);
}

export async function deleteProject(slug: string): Promise<ProjectActionResult> {
  if (!SLUG_RE.test(slug)) return { ok: false, message: "Invalid project." };
  const token = await getAccessToken();
  if (!token) return EXPIRED;
  try {
    const project = await apiFetch<ProjectDetail>(`/projects/${slug}`, { token });
    await apiFetch(`/projects/${slug}`, { method: "DELETE", token });
    refreshCaches(project);
  } catch (error) {
    return failure(error);
  }
  redirect("/dashboard?deleted=project");
}
