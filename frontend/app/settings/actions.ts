"use server";

import { updateTag } from "next/cache";
import { redirect } from "next/navigation";

import { unstable_update } from "@/auth";
import { ApiError, apiFetch } from "@/lib/api";
import { getAccessToken } from "@/lib/session";
import { studentTag } from "@/lib/students";
import type { Me } from "@/lib/types";
import { profileSchema, type ProfileFormValues } from "@/lib/validation/profile";

export type SaveProfileResult =
  | { ok: true; username: string }
  | { ok: false; message: string; field?: keyof ProfileFormValues };

/** Create/update the student's profile. Input comes from the browser -> validate again here. */
export async function saveProfile(input: unknown): Promise<SaveProfileResult> {
  const parsed = profileSchema.safeParse(input);
  if (!parsed.success) return { ok: false, message: "Please fix the highlighted fields." };

  const token = await getAccessToken();
  if (!token) return { ok: false, message: "Your session expired. Please sign in again." };

  let previousUsername: string | undefined;
  try {
    previousUsername = (await apiFetch<Me>("/me", { token })).student_profile?.username;
    await apiFetch<Me>("/me/profile", { method: "PUT", body: parsed.data, token });
  } catch (error) {
    if (error instanceof ApiError) {
      if (error.status === 409) return { ok: false, field: "username", message: error.detail };
      if (error.status === 401) return { ok: false, message: "Your session expired. Please sign in again." };
      if (error.status === 403) return { ok: false, message: "Only students can have a profile." };
      if (error.status === 422) return { ok: false, message: "Some fields are invalid. Please check them." };
    }
    return { ok: false, message: "Could not save your profile. Please try again." };
  }

  // Public profile page is cached (ISR-style) -> show the change immediately.
  updateTag(studentTag(parsed.data.username));
  if (previousUsername && previousUsername !== parsed.data.username) {
    updateTag(studentTag(previousUsername));
  }
  await unstable_update({}); // refresh display name in the session
  return { ok: true, username: parsed.data.username };
}

export async function saveNotifications(formData: FormData) {
  const token = await getAccessToken();
  if (!token) redirect("/login?callbackUrl=/settings");
  const enabled = formData.get("email_notifications") === "on";
  try {
    await apiFetch("/me/settings", {
      method: "PATCH",
      body: { email_notifications: enabled },
      token,
    });
  } catch {
    redirect("/settings?error=notifications");
  }
  redirect("/settings?saved=notifications");
}
