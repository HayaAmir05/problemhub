"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useTransition } from "react";
import { Controller, useForm, useWatch } from "react-hook-form";
import { toast } from "sonner";

import { saveProfile } from "@/app/settings/actions";
import { TagInput } from "@/components/tag-input";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  profileSchema,
  type ProfileFormInput,
  type ProfileFormValues,
  USERNAME_RULE,
} from "@/lib/validation/profile";

interface ProfileFormProps {
  defaultValues: ProfileFormInput;
  /** First-time setup (after onboarding): go to the dashboard when saved. */
  isSetup?: boolean;
}

export function ProfileForm({ defaultValues, isSetup = false }: ProfileFormProps) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const {
    register,
    control,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<ProfileFormInput, unknown, ProfileFormValues>({
    resolver: zodResolver(profileSchema),
    defaultValues,
    mode: "onTouched",
  });

  const bioLength = useWatch({ control, name: "bio" })?.length ?? 0;

  function onSubmit(values: ProfileFormValues) {
    startTransition(async () => {
      const result = await saveProfile(values);
      if (!result.ok) {
        if (result.field) setError(result.field, { message: result.message });
        toast.error(result.message);
        return;
      }
      toast.success("Profile saved", {
        action: {
          label: "View",
          onClick: () => router.push(`/students/${result.username}`),
        },
      });
      if (isSetup) router.push("/dashboard");
      else router.refresh();
    });
  }

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate className="flex flex-col gap-5">
      <Field id="name" label="Full name" error={errors.name?.message}>
        <Input id="name" autoComplete="name" aria-invalid={!!errors.name} {...register("name")} />
      </Field>

      <Field
        id="username"
        label="Username"
        hint={`Your public page: /students/your_username. ${USERNAME_RULE}.`}
        error={errors.username?.message}
      >
        <Input
          id="username"
          autoComplete="username"
          autoCapitalize="none"
          spellCheck={false}
          aria-invalid={!!errors.username}
          {...register("username")}
        />
      </Field>

      <Field id="bio" label="Short bio" hint={`${bioLength}/280`} error={errors.bio?.message}>
        <Textarea id="bio" rows={3} aria-invalid={!!errors.bio} {...register("bio")} />
      </Field>

      <div className="grid gap-5 sm:grid-cols-2">
        <Field id="university" label="University" error={errors.university?.message}>
          <Input id="university" aria-invalid={!!errors.university} {...register("university")} />
        </Field>
        <Field id="degree" label="Degree" error={errors.degree?.message}>
          <Input
            id="degree"
            placeholder="BS Computer Science"
            aria-invalid={!!errors.degree}
            {...register("degree")}
          />
        </Field>
      </div>

      <Field id="skills" label="Skills" error={errors.skills?.message ?? errors.skills?.[0]?.message}>
        <Controller
          control={control}
          name="skills"
          render={({ field }) => (
            <TagInput
              id="skills"
              value={field.value}
              onChange={field.onChange}
              invalid={!!errors.skills}
              placeholder="e.g. React, Python, Figma"
            />
          )}
        />
      </Field>

      <div className="grid gap-5 sm:grid-cols-2">
        <Field id="github_url" label="GitHub (optional)" error={errors.github_url?.message}>
          <Input
            id="github_url"
            type="url"
            placeholder="https://github.com/you"
            aria-invalid={!!errors.github_url}
            {...register("github_url")}
          />
        </Field>
        <Field id="portfolio_url" label="Portfolio (optional)" error={errors.portfolio_url?.message}>
          <Input
            id="portfolio_url"
            type="url"
            placeholder="https://your-site.com"
            aria-invalid={!!errors.portfolio_url}
            {...register("portfolio_url")}
          />
        </Field>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <Button type="submit" size="lg" disabled={pending}>
          {pending ? "Saving…" : isSetup ? "Save and continue" : "Save profile"}
        </Button>
        {isSetup && (
          <Link href="/dashboard" className="text-sm text-muted-foreground underline-offset-4 hover:underline">
            Skip for now
          </Link>
        )}
      </div>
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
