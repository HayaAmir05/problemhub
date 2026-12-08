import { z } from "zod";

/**
 * Project showcase form. Mirrors backend/app/schemas/project.py.
 * The form sends its RAW values to the server action, which parses them with this same schema
 * (so client and server validation can never disagree).
 */

function isHttpUrl(v: string, httpsOnly = false): boolean {
  try {
    const u = new URL(v);
    return (httpsOnly ? u.protocol === "https:" : u.protocol === "http:" || u.protocol === "https:") && !v.includes(" ");
  } catch {
    return false;
  }
}

const optionalUrl = z
  .string()
  .trim()
  .max(300, "URL is too long")
  .refine((v) => v === "" || isHttpUrl(v), "Must be a full link starting with http:// or https://");

export const projectSchema = z
  .object({
    title: z.string().trim().min(5, "At least 5 characters").max(150, "At most 150 characters"),
    description: z
      .string()
      .trim()
      .min(30, "Describe your project in at least 30 characters")
      .max(5000, "At most 5000 characters"),
    technologies: z.array(z.string().trim().min(1).max(40)).max(20, "At most 20 technologies"),
    github_url: optionalUrl.refine((v) => {
      if (v === "" || !isHttpUrl(v)) return true;
      const host = new URL(v).hostname.toLowerCase();
      return host === "github.com" || host === "www.github.com";
    }, "Must be a github.com link"),
    demo_url: optionalUrl,
    other_links: z
      .array(
        z.object({
          label: z.string().trim().min(1, "Label required").max(50),
          url: z.string().trim().refine((v) => isHttpUrl(v), "Must be a valid http(s) link"),
        }),
      )
      .max(5, "At most 5 links"),
    media_text: z.string().refine(
      (v) =>
        v
          .split("\n")
          .map((l) => l.trim())
          .filter(Boolean)
          .every((l) => isHttpUrl(l, true)),
      "Each line must be an https:// image link",
    ),
  })
  .transform(({ media_text, ...rest }) => ({
    ...rest,
    github_url: rest.github_url || null,
    demo_url: rest.demo_url || null,
    media_urls: media_text
      .split("\n")
      .map((l) => l.trim())
      .filter(Boolean),
  }))
  .refine((v) => v.media_urls.length <= 6, { message: "At most 6 images", path: ["media_text"] });

export type ProjectFormInput = z.input<typeof projectSchema>;
export type ProjectFormValues = z.output<typeof projectSchema>;
