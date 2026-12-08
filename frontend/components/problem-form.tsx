"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useTransition } from "react";
import { useForm, useWatch } from "react-hook-form";
import { toast } from "sonner";

import { createProblem, updateProblem } from "@/app/problems/actions";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import type { Category } from "@/lib/types";
import {
  CURRENCIES,
  problemSchema,
  type ProblemFormInput,
  type ProblemFormValues,
} from "@/lib/validation/problem";

const selectClass =
  "h-8 w-full rounded-lg border border-input bg-transparent px-2.5 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 aria-invalid:border-destructive dark:bg-input/30";

interface ProblemFormProps {
  categories: Category[];
  defaultValues?: ProblemFormInput;
  /** Set when editing an existing problem. */
  slug?: string;
}

const EMPTY: ProblemFormInput = {
  title: "",
  description: "",
  category: "",
  wants_to_buy: false,
  estimated_budget: "",
  budget_currency: "USD",
};

export function ProblemForm({ categories, defaultValues = EMPTY, slug }: ProblemFormProps) {
  const [pending, startTransition] = useTransition();
  const {
    register,
    control,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<ProblemFormInput, unknown, ProblemFormValues>({
    resolver: zodResolver(problemSchema),
    defaultValues,
    mode: "onTouched",
  });
  const wantsToBuy = useWatch({ control, name: "wants_to_buy" });
  const titleLength = useWatch({ control, name: "title" })?.length ?? 0;
  const descriptionLength = useWatch({ control, name: "description" })?.length ?? 0;

  function onSubmit(values: ProblemFormValues) {
    startTransition(async () => {
      // On success the action redirects to the problem page; we only get a result on failure.
      const result = slug ? await updateProblem(slug, values) : await createProblem(values);
      if (result && !result.ok) {
        if (result.field) setError(result.field, { message: result.message });
        toast.error(result.message);
      }
    });
  }

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate className="flex flex-col gap-5">
      <Field id="title" label="Problem title" hint={`${titleLength}/150 — a short, clear summary`} error={errors.title?.message}>
        <Input
          id="title"
          placeholder="e.g. Small shops can't keep track of their stock"
          aria-invalid={!!errors.title}
          {...register("title")}
        />
      </Field>

      <Field
        id="description"
        label="Describe the problem"
        hint={`${descriptionLength}/5000 — who faces it, how it is handled today, what makes it hard`}
        error={errors.description?.message}
      >
        <Textarea id="description" rows={8} aria-invalid={!!errors.description} {...register("description")} />
      </Field>

      <Field id="category" label="Category" error={errors.category?.message}>
        <select id="category" className={selectClass} aria-invalid={!!errors.category} {...register("category")}>
          <option value="">Choose a category…</option>
          {categories.map((c) => (
            <option key={c.slug} value={c.slug}>
              {c.name}
            </option>
          ))}
        </select>
      </Field>

      <fieldset className="flex flex-col gap-3 rounded-lg border p-4">
        <legend className="px-1 text-sm font-medium">Interest in a solution (optional)</legend>
        <label className="flex items-start gap-2 text-sm">
          <input type="checkbox" className="mt-0.5 size-4 accent-primary" {...register("wants_to_buy")} />
          I would be interested in buying a solution if a student builds one.
        </label>
        {wantsToBuy && (
          <div className="grid gap-3 sm:grid-cols-[1fr_8rem]">
            <Field id="estimated_budget" label="Estimated budget" error={errors.estimated_budget?.message}>
              <Input
                id="estimated_budget"
                inputMode="decimal"
                placeholder="e.g. 200"
                aria-invalid={!!errors.estimated_budget}
                {...register("estimated_budget")}
              />
            </Field>
            <Field id="budget_currency" label="Currency" error={errors.budget_currency?.message}>
              <select id="budget_currency" className={selectClass} {...register("budget_currency")}>
                {CURRENCIES.map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
            </Field>
          </div>
        )}
        {/* FUTURE: payments / purchasing solutions are out of scope for this build. */}
      </fieldset>

      <Button type="submit" size="lg" disabled={pending} className="self-start">
        {pending ? "Saving…" : slug ? "Save changes" : "Submit problem"}
      </Button>
    </form>
  );
}

function Field({
  id,
  label,
  hint,
  error,
  children,
}: {
  id: string;
  label: string;
  hint?: string;
  error?: string;
  children: React.ReactNode;
}) {
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      {children}
      {error ? (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      ) : (
        hint && <p className="text-xs text-muted-foreground">{hint}</p>
      )}
    </div>
  );
}
