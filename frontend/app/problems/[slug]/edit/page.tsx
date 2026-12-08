import type { Metadata } from "next";
import { notFound, redirect } from "next/navigation";
import { Suspense } from "react";

import { ProblemForm } from "@/components/problem-form";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiError, apiFetch } from "@/lib/api";
import { getCategories } from "@/lib/problems";
import { getAccessToken } from "@/lib/session";
import type { ProblemDetail } from "@/lib/types";
import { CURRENCIES } from "@/lib/validation/problem";

export const metadata: Metadata = { title: "Edit problem", robots: { index: false } };

export default function EditProblemPage({ params }: PageProps<"/problems/[slug]/edit">) {
  return (
    <div className="mx-auto max-w-2xl">
      <Suspense fallback={<div className="h-96 animate-pulse rounded-xl bg-muted" />}>
        <EditProblem params={params} />
      </Suspense>
    </div>
  );
}

async function EditProblem({ params }: Pick<PageProps<"/problems/[slug]/edit">, "params">) {
  const { slug } = await params;
  if (!/^[a-z0-9-]{1,80}$/.test(slug)) notFound();
  const token = await getAccessToken();
  if (!token) redirect(`/login?callbackUrl=/problems/${slug}/edit`);

  // Fresh (uncached) read with the user's token -> backend tells us if they own it.
  let problem: ProblemDetail;
  try {
    problem = await apiFetch<ProblemDetail>(`/problems/${slug}`, { token });
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) notFound();
    throw error;
  }
  if (!problem.is_owner) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>You can&apos;t edit this problem</CardTitle>
          <CardDescription>Only the person who submitted it can make changes.</CardDescription>
        </CardHeader>
      </Card>
    );
  }

  const categories = await getCategories();
  const currency = (CURRENCIES as readonly string[]).includes(problem.budget_currency)
    ? (problem.budget_currency as (typeof CURRENCIES)[number])
    : "USD";

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-2xl">Edit problem</CardTitle>
        <CardDescription>
          Changing the title or description will re-run the AI analysis.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <ProblemForm
          slug={problem.slug}
          categories={categories}
          defaultValues={{
            title: problem.title,
            description: problem.description,
            category: problem.category.slug,
            wants_to_buy: problem.wants_to_buy,
            estimated_budget: problem.estimated_budget ?? "",
            budget_currency: currency,
          }}
        />
      </CardContent>
    </Card>
  );
}
