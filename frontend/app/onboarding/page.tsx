import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { Suspense } from "react";

import { chooseRole } from "@/app/onboarding/actions";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { getSession } from "@/lib/session";

export const metadata: Metadata = { title: "Welcome", robots: { index: false } };

const ROLES = [
  {
    value: "submitter",
    title: "I have a problem",
    description: "Post real-world problems you face. Students may build solutions for them.",
    cta: "Continue as Problem Submitter",
  },
  {
    value: "student",
    title: "I'm a student",
    description: "Find real problems for your semester project or FYP, showcase your work — and post problems you face too.",
    cta: "Continue as Student",
  },
] as const;

export default function OnboardingPage({ searchParams }: PageProps<"/onboarding">) {
  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-6 py-6">
      <Suspense fallback={<div className="h-48 animate-pulse rounded-xl bg-muted" />}>
        <RolePicker searchParams={searchParams} />
      </Suspense>
    </div>
  );
}

async function RolePicker({ searchParams }: Pick<PageProps<"/onboarding">, "searchParams">) {
  const session = await getSession();
  if (!session) redirect("/login?callbackUrl=/onboarding");
  if (session.user.role) redirect("/dashboard");
  const { error } = await searchParams;

  return (
    <>
      <div>
        <h1 className="text-2xl font-bold">Welcome, {session.user.name}!</h1>
        <p className="text-muted-foreground">
          How will you use ProblemHub? You can choose this only once.
        </p>
      </div>
      {error && (
        <p role="alert" className="rounded-lg bg-destructive/10 p-3 text-sm text-destructive">
          Could not save your choice. Please try again.
        </p>
      )}
      <div className="grid gap-4 sm:grid-cols-2">
        {ROLES.map((role) => (
          <Card key={role.value}>
            <CardHeader>
              <CardTitle>{role.title}</CardTitle>
              <CardDescription>{role.description}</CardDescription>
            </CardHeader>
            <CardContent>
              <form action={chooseRole}>
                <input type="hidden" name="role" value={role.value} />
                <Button type="submit" className="w-full">
                  {role.cta}
                </Button>
              </form>
            </CardContent>
          </Card>
        ))}
      </div>
    </>
  );
}
