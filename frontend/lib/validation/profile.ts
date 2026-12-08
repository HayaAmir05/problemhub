import { z } from "zod";

/**
 * Student profile form schema. Used by the client form (instant feedback) AND re-checked in the
 * server action. The backend (Pydantic) validates again — it is the real security boundary.
 * Keep in sync with backend/app/schemas/profile.py.
 */

function isHttpUrl(value: string): boolean {
  try {
    const url = new URL(value);
    return (url.protocol === "http:" || url.protocol === "https:") && !value.includes(" ");
  } catch {
    return false;
  }
}

const optionalUrl = z
  .string()
  .trim()
  .max(300, "URL is too long (max 300 characters)")
  .refine((v) => v === "" || isHttpUrl(v), "Must be a full link starting with http:// or https://");

export const USERNAME_RULE = "3–30 characters: lowercase letters, numbers or _";

export const profileSchema = z.object({
  name: z.string().trim().min(1, "Name is required").max(100, "Max 100 characters"),
  username: z
    .string()
    .trim()
    .toLowerCase()
    .regex(/^[a-z0-9_]{3,30}$/, USERNAME_RULE),
  bio: z.string().trim().max(280, "Max 280 characters"),
  university: z.string().trim().max(150, "Max 150 characters"),
  degree: z.string().trim().max(150, "Max 150 characters"),
  skills: z
    .array(z.string().trim().min(1).max(40, "Each skill: max 40 characters"))
    .max(20, "At most 20 skills"),
  github_url: optionalUrl.refine((v) => {
    if (v === "" || !isHttpUrl(v)) return true;
    const host = new URL(v).hostname.toLowerCase();
    return host === "github.com" || host === "www.github.com";
  }, "Must be a github.com link"),
  portfolio_url: optionalUrl,
});

export type ProfileFormInput = z.input<typeof profileSchema>;
export type ProfileFormValues = z.output<typeof profileSchema>;
