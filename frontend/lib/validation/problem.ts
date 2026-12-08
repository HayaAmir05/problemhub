import { z } from "zod";

/** Problem form schema (client + server action). Mirrors backend/app/schemas/problem.py. */

export const CURRENCIES = ["USD", "PKR", "EUR", "GBP", "INR", "AED", "SAR", "CAD", "AUD"] as const;

export const problemSchema = z
  .object({
    title: z
      .string()
      .trim()
      .min(10, "Title must be at least 10 characters")
      .max(150, "Title must be at most 150 characters"),
    description: z
      .string()
      .trim()
      .min(30, "Please describe the problem in at least 30 characters")
      .max(5000, "Description must be at most 5000 characters"),
    category: z.string().min(1, "Choose a category"),
    wants_to_buy: z.boolean(),
    // Accept null too: the server action re-validates the client's already-transformed values
    // (where an empty budget became null). Validation must be idempotent.
    estimated_budget: z
      .string()
      .nullable()
      .transform((v) => (v ?? "").trim())
      .refine((v) => v === "" || /^\d{1,10}(\.\d{1,2})?$/.test(v), "Enter an amount like 150 or 150.50"),
    budget_currency: z.enum(CURRENCIES),
  })
  .transform((v) => ({
    ...v,
    // Budget only matters if the submitter would buy a solution; "" -> null.
    estimated_budget: v.wants_to_buy && v.estimated_budget !== "" ? v.estimated_budget : null,
  }));

export type ProblemFormInput = z.input<typeof problemSchema>;
export type ProblemFormValues = z.output<typeof problemSchema>;
