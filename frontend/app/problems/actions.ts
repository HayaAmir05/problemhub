"use server";

import { updateTag } from "next/cache";
import { redirect } from "next/navigation";

import { ApiError, apiFetch } from "@/lib/api";
import { PROBLEMS_TAG, problemTag } from "@/lib/problems";
import { getAccessToken } from "@/lib/session";
import type { Analysis, ProblemDetail } from "@/lib/types";
import { problemSchema, type ProblemFormValues } from "@/lib/validation/problem";

export type ProblemActionResult = { ok: false; message: string; field?: keyof ProblemFormValues };

const SLUG_RE = /^[a-z0-9-]{1,80}$/;

function failure(error: unknown): ProblemActionResult {
  if (error instanceof ApiError) {
    if (error.status === 401) return { ok: false, message: "Your session expired. Please sign in again." };
    if (error.status === 403) return { ok: false, message: "You are not allowed to do this." };
    if (error.status === 404) return { ok: false, message: "This problem no longer exists." };
    if (error.status === 422 && error.detail === "Unknown category") {
      return { ok: false, field: "category", message: "Choose a valid category." };
    }
    if (error.status === 422) return { ok: false, message: "Some fields are invalid. Please check them." };
  }
  return { ok: false, message: "Something went wrong. Please try again." };
}

/** Create a problem, then go to its page. Input comes from the browser -> validate again. */
export async function createProblem(input: unknown): Promise<ProblemActionResult> {
  const parsed = problemSchema.safeParse(input);
  if (!parsed.success) return { ok: false, message: "Please fix the highlighted fields." };
  const token = await getAccessToken();
  if (!token) return { ok: false, message: "Your session expired. Please sign in again." };

  let problem: ProblemDetail;
  try {
    problem = await apiFetch<ProblemDetail>("/problems", { method: "POST", body: parsed.data, token });
  } catch (error) {
    return failure(error);
  }
  updateTag(PROBLEMS_TAG);
  redirect(`/problems/${problem.slug}?created=1`);
}

export async function updateProblem(slug: string, input: unknown): Promise<ProblemActionResult> {
  if (!SLUG_RE.test(slug)) return { ok: false, message: "Invalid problem." };
  const parsed = problemSchema.safeParse(input);
  if (!parsed.success) return { ok: false, message: "Please fix the highlighted fields." };
  const token = await getAccessToken();
  if (!token) return { ok: false, message: "Your session expired. Please sign in again." };

  try {
    await apiFetch<ProblemDetail>(`/problems/${slug}`, { method: "PUT", body: parsed.data, token });
  } catch (error) {
    return failure(error);
  }
  updateTag(problemTag(slug));
  updateTag(PROBLEMS_TAG);
  redirect(`/problems/${slug}?updated=1`);
}

export type RetryResult = { ok: true; analysis: Analysis } | { ok: false; message: string };

/** Re-run a failed AI analysis (owner or student; backend enforces limits). */
export async function retryAnalysis(slug: string): Promise<RetryResult> {
  if (!SLUG_RE.test(slug)) return { ok: false, message: "Invalid problem." };
  const token = await getAccessToken();
  if (!token) return { ok: false, message: "Please sign in to retry the analysis." };
  try {
    const analysis = await apiFetch<Analysis>(`/problems/${slug}/analysis/retry`, {
      method: "POST",
      token,
    });
    updateTag(problemTag(slug));
    return { ok: true, analysis };
  } catch (error) {
    if (error instanceof ApiError) {
      if (error.status === 429) return { ok: false, message: "Too many retries. Please try again later." };
      if (error.status === 403) return { ok: false, message: "Only the owner or a student can retry." };
      if (error.status === 409) return { ok: false, message: error.detail };
    }
    return { ok: false, message: "Could not restart the analysis. Please try again." };
  }
}

export async function deleteProblem(slug: string): Promise<ProblemActionResult> {
  if (!SLUG_RE.test(slug)) return { ok: false, message: "Invalid problem." };
  const token = await getAccessToken();
  if (!token) return { ok: false, message: "Your session expired. Please sign in again." };
  try {
    await apiFetch(`/problems/${slug}`, { method: "DELETE", token });
  } catch (error) {
    return failure(error);
  }
  updateTag(problemTag(slug));
  updateTag(PROBLEMS_TAG);
  redirect("/dashboard?deleted=1");
}
