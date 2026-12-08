import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { Suspense } from "react";

import { ProblemForm } from "@/components/problem-form";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { getCategories } from "@/lib/problems";
import { getSession } from "@/lib/session";

export const metadata: Metadata = { title: "Submit a problem", robots: { index: false } };

export default function NewProblemPage() {
  return (
    <div className="mx-auto max-w-2xl">
      <Suspense fallback={<div className="h-96 animate-pulse rounded-xl bg-muted" />}>
        <NewProblem />
      </Suspense>
    </div>
  );
}

async function NewProblem() {
  const session = await getSession();
  if (!session) redirect("/login?callbackUrl=/problems/new");

  if (!session.user.role) redirect("/onboarding");
  // Everyone with a role can post (students face real problems too). See docs/DECISIONS.md.

  const categories = await getCategories();
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-2xl">Submit a problem</CardTitle>
        <CardDescription>
          Describe a real problem you face. Students may build software for it, and our AI will add
          an analysis to help them get started.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <ProblemForm categories={categories} />
      </CardContent>
    </Card>
  );
}
