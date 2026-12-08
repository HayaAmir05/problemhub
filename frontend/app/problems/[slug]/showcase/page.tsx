import type { Metadata } from "next";
import Link from "next/link";
import { notFound, redirect } from "next/navigation";
import { Suspense } from "react";

import { ProjectForm } from "@/components/project-form";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { apiFetch } from "@/lib/api";
import { getProblem } from "@/lib/problems";
import { getAccessToken } from "@/lib/session";
import type { Me, ProblemDetail } from "@/lib/types";

export const metadata: Metadata = { title: "Showcase your project", robots: { index: false } };

export default function ShowcasePage({ params }: PageProps<"/problems/[slug]/showcase">) {
  return (
    <div className="mx-auto max-w-2xl">
      <Suspense fallback={<div className="h-96 animate-pulse rounded-xl bg-muted" />}>
        <Showcase params={params} />
      </Suspense>
    </div>
  );
}

async function Showcase({ params }: Pick<PageProps<"/problems/[slug]/showcase">, "params">) {
  const { slug } = await params;
  const problem = await getProblem(slug);
  if (!problem) notFound();
  const token = await getAccessToken();
  if (!token) redirect(`/login?callbackUrl=/problems/${slug}/showcase`);
  const me = await apiFetch<Me>("/me", { token });

  if (me.role !== "student") {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Only students can showcase projects</CardTitle>
          <CardDescription>Problem submitters can follow the projects built for their problems.</CardDescription>
        </CardHeader>
      </Card>
    );
  }
  const viewerProblem = await apiFetch<ProblemDetail>(`/problems/${slug}`, { token }).catch(() => null);
  if (viewerProblem?.is_owner) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>This is your own problem</CardTitle>
          <CardDescription>
            You can&apos;t showcase a project on a problem you posted. Other students can build it.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Link href="/problems" className={buttonVariants()}>Browse other problems</Link>
        </CardContent>
      </Card>
    );
  }
  if (!me.student_profile) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Create your profile first</CardTitle>
          <CardDescription>Your project will link to your public student profile.</CardDescription>
        </CardHeader>
        <CardContent>
          <Link href="/settings?welcome=1" className={buttonVariants()}>Set up profile</Link>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-2xl">Showcase your project</CardTitle>
        <CardDescription>
          For the problem:{" "}
          <Link href={`/problems/${problem.slug}`} className="font-medium text-primary hover:underline">
            {problem.title}
          </Link>
          . The submitter will be notified by email.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <ProjectForm problemSlug={problem.slug} />
      </CardContent>
    </Card>
  );
}
