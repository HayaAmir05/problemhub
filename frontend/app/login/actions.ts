"use server";

import { AuthError } from "next-auth";
import { redirect } from "next/navigation";

import { signIn } from "@/auth";
import { safeCallbackUrl } from "@/lib/auth-config";

function failed(error: AuthError): never {
  redirect(`/login?error=${encodeURIComponent(error.type)}`);
}

export async function signInWithGoogle(formData: FormData) {
  try {
    await signIn("google", { redirectTo: safeCallbackUrl(formData.get("callbackUrl")) });
  } catch (error) {
    if (error instanceof AuthError) failed(error);
    throw error; // Next.js redirect "errors" must propagate
  }
}

/** DEV ONLY: used when AUTH_MODE=mock. */
export async function signInWithMockGoogle(formData: FormData) {
  try {
    await signIn("mock-google", {
      email: formData.get("email"),
      name: formData.get("name"),
      redirectTo: safeCallbackUrl(formData.get("callbackUrl")),
    });
  } catch (error) {
    if (error instanceof AuthError) failed(error);
    throw error;
  }
}
