"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { PlusIcon, XIcon } from "lucide-react";
import { useTransition } from "react";
import { Controller, useFieldArray, useForm } from "react-hook-form";
import { toast } from "sonner";

import { createProject, updateProject } from "@/app/projects/actions";
import { TagInput } from "@/components/tag-input";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { projectSchema, type ProjectFormInput, type ProjectFormValues } from "@/lib/validation/project";

const EMPTY: ProjectFormInput = {
  title: "",
  description: "",
  technologies: [],
  github_url: "",
  demo_url: "",
  other_links: [],
  media_text: "",
};

export function ProjectForm({
  problemSlug,
  projectSlug,
  defaultValues = EMPTY,
}: {
  problemSlug?: string;
  projectSlug?: string;
  defaultValues?: ProjectFormInput;
}) {
  const [pending, startTransition] = useTransition();
  const {
    register,
    control,
    handleSubmit,
    getValues,
    formState: { errors },
  } = useForm<ProjectFormInput, unknown, ProjectFormValues>({
    resolver: zodResolver(projectSchema),
    defaultValues,
    mode: "onTouched",
  });
  const links = useFieldArray({ control, name: "other_links" });

  function onSubmit() {
    // Send RAW values; the server action validates them with the same schema.
    const raw = getValues();
    startTransition(async () => {
      const result = projectSlug ? await updateProject(projectSlug, raw) : await createProject(problemSlug ?? "", raw);
      if (result && !result.ok) toast.error(result.message);
    });
  }

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate className="flex flex-col gap-5">
      <Field id="title" label="Project title" error={errors.title?.message}>
        <Input id="title" aria-invalid={!!errors.title} {...register("title")} />
      </Field>
      <Field id="description" label="What did you build?" hint="How it solves the problem, key features, what you learned" error={errors.description?.message}>
        <Textarea id="description" rows={6} aria-invalid={!!errors.description} {...register("description")} />
      </Field>
      <Field id="technologies" label="Technologies used" error={errors.technologies?.message}>
        <Controller
          control={control}
          name="technologies"
          render={({ field }) => (
            <TagInput id="technologies" value={field.value} onChange={field.onChange} placeholder="e.g. React, FastAPI" />
          )}
        />
      </Field>
      <div className="grid gap-5 sm:grid-cols-2">
        <Field id="github_url" label="GitHub repository" error={errors.github_url?.message}>
          <Input id="github_url" type="url" placeholder="https://github.com/you/repo" aria-invalid={!!errors.github_url} {...register("github_url")} />
        </Field>
        <Field id="demo_url" label="Live demo" error={errors.demo_url?.message}>
          <Input id="demo_url" type="url" placeholder="https://…" aria-invalid={!!errors.demo_url} {...register("demo_url")} />
        </Field>
      </div>

      <fieldset className="flex flex-col gap-2">
        <legend className="text-sm font-medium">Other links (optional, max 5)</legend>
        {links.fields.map((f, i) => (
          <div key={f.id} className="flex flex-col gap-1">
            <div className="flex gap-2">
              <Input aria-label={`Link ${i + 1} label`} placeholder="Label (e.g. Video)" className="w-40" {...register(`other_links.${i}.label`)} />
              <Input aria-label={`Link ${i + 1} URL`} placeholder="https://…" {...register(`other_links.${i}.url`)} />
              <Button type="button" variant="ghost" size="icon" onClick={() => links.remove(i)} aria-label={`Remove link ${i + 1}`}>
                <XIcon />
              </Button>
            </div>
            {(errors.other_links?.[i]?.label || errors.other_links?.[i]?.url) && (
              <p role="alert" className="text-sm text-destructive">
                {errors.other_links?.[i]?.label?.message ?? errors.other_links?.[i]?.url?.message}
              </p>
            )}
          </div>
        ))}
        {links.fields.length < 5 && (
          <Button type="button" variant="outline" size="sm" className="self-start" onClick={() => links.append({ label: "", url: "" })}>
            <PlusIcon /> Add link
          </Button>
        )}
      </fieldset>

      <Field id="media_text" label="Screenshot image links (optional)" hint="One https:// image URL per line, max 6" error={errors.media_text?.message}>
        <Textarea id="media_text" rows={3} placeholder="https://i.imgur.com/example.png" aria-invalid={!!errors.media_text} {...register("media_text")} />
      </Field>

      <Button type="submit" size="lg" disabled={pending} className="self-start">
        {pending ? "Saving…" : projectSlug ? "Save changes" : "Showcase project"}
      </Button>
    </form>
  );
}

function Field({ id, label, hint, error, children }: { id: string; label: string; hint?: string; error?: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      {children}
      {error ? (
        <p role="alert" className="text-sm text-destructive">{error}</p>
      ) : (
        hint && <p className="text-xs text-muted-foreground">{hint}</p>
      )}
    </div>
  );
}
