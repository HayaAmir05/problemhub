import type { Metadata } from "next";
import { notFound, redirect } from "next/navigation";
import { Suspense } from "react";

import { ProjectForm } from "@/components/project-form";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiError, apiFetch } from "@/lib/api";
import { getAccessToken } from "@/lib/session";
import type { ProjectDetail } from "@/lib/types";

export const metadata: Metadata = { title: "Edit project", robots: { index: false } };

export default function EditProjectPage({ params }: PageProps<"/projects/[slug]/edit">) {
  return (
    <div className="mx-auto max-w-2xl">
      <Suspense fallback={<div className="h-96 animate-pulse rounded-xl bg-muted" />}>
        <EditProject params={params} />
      </Suspense>
    </div>
  );
}

async function EditProject({ params }: Pick<PageProps<"/projects/[slug]/edit">, "params">) {
  const { slug } = await params;
  if (!/^[a-z0-9-]{1,80}$/.test(slug)) notFound();
  const token = await getAccessToken();
  if (!token) redirect(`/login?callbackUrl=/projects/${slug}/edit`);
  let project: ProjectDetail;
  try {
    project = await apiFetch<ProjectDetail>(`/projects/${slug}`, { token });
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) notFound();
    throw error;
  }
  if (!project.is_owner) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>You can&apos;t edit this project</CardTitle>
        </CardHeader>
      </Card>
    );
  }
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-2xl">Edit project</CardTitle>
      </CardHeader>
      <CardContent>
        <ProjectForm
          projectSlug={project.slug}
          defaultValues={{
            title: project.title,
            description: project.description,
            technologies: project.technologies,
            github_url: project.github_url ?? "",
            demo_url: project.demo_url ?? "",
            other_links: project.other_links,
            media_text: project.media_urls.join("\n"),
          }}
        />
      </CardContent>
    </Card>
  );
}
