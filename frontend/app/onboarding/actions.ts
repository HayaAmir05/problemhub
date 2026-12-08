"use server";

import { redirect } from "next/navigation";
import { z } from "zod";

import { unstable_update } from "@/auth";
import { ApiError, apiFetch } from "@/lib/api";
import { getAccessToken } from "@/lib/session";

const roleSchema = z.enum(["submitter", "student"]);

export async function chooseRole(formData: FormData) {
  const role = roleSchema.safeParse(formData.get("role"));
  if (!role.success) redirect("/onboarding?error=invalid");

  const token = await getAccessToken();
  if (!token) redirect("/login?callbackUrl=/onboarding");

  try {
    await apiFetch("/me/role", { method: "POST", body: { role: role.data }, token });
  } catch (error) {
    // 409 = role already chosen (e.g. double submit) -> just continue with the stored role.
    if (!(error instanceof ApiError && error.status === 409)) redirect("/onboarding?error=failed");
  }

  // Refresh the session; the jwt callback re-reads the role from the backend.
  await unstable_update({});
  // Students continue to profile setup; submitters go straight to their dashboard.
  redirect(role.data === "student" ? "/settings?welcome=1" : "/dashboard");
}
