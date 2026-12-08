import { CodeIcon, ExternalLinkIcon } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { DeleteProjectButton } from "@/components/delete-project-button";
import { JsonLd } from "@/components/json-ld";
import { formatDate } from "@/components/problem-badges";
import { UserAvatar } from "@/components/user-avatar";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { apiFetch } from "@/lib/api";
import { getProject } from "@/lib/projects";
import { absoluteUrl, metaDescription, SITE_NAME } from "@/lib/seo";
import { getAccessToken, getSession } from "@/lib/session";
import type { ProjectDetail } from "@/lib/types";

export async function generateMetadata({ params }: PageProps<"/projects/[slug]">): Promise<Metadata> {
  const { slug } = await params;
  const project = await getProject(slug);
  if (!project) return { title: "Project not found", robots: { index: false } };
  const title = `${project.title} — by ${project.student.name}`;
  const description = metaDescription(project.description);
  const url = `/projects/${project.slug}`;
  // First screenshot as preview image (https only, validated by the API).
  const images = project.media_urls.slice(0, 1).map((src) => ({ url: src, alt: project.title }));
  return {
    title,
    description,
    alternates: { canonical: url },
    openGraph: {
      siteName: SITE_NAME,
      type: "article",
      url,
      title,
      description,
      publishedTime: project.created_at,
      modifiedTime: project.updated_at,
      authors: [absoluteUrl(`/students/${project.student.username}`)],
      images,
    },
    twitter: { card: images.length ? "summary_large_image" : "summary", title, description },
  };
}

function projectJsonLd(project: ProjectDetail) {
  const url = absoluteUrl(`/projects/${project.slug}`);
  return {
    "@context": "https://schema.org",
    "@type": "SoftwareSourceCode",
    "@id": url,
    url,
    name: project.title,
    description: metaDescription(project.description, 500),
    dateCreated: project.created_at,
    dateModified: project.updated_at,
    codeRepository: project.github_url ?? undefined,
    keywords: project.technologies.join(", ") || undefined,
    image: project.media_urls.length ? project.media_urls : undefined,
    author: {
      "@type": "Person",
      name: project.student.name,
      url: absoluteUrl(`/students/${project.student.username}`),
    },
    isBasedOn: {
      "@type": "CreativeWork",
      name: project.problem.title,
      url: absoluteUrl(`/problems/${project.problem.slug}`),
    },
  };
}

export default function ProjectPage({ params, searchParams }: PageProps<"/projects/[slug]">) {
  return (
    <Suspense fallback={<div className="h-96 animate-pulse rounded-xl bg-muted" />}>
      <Project params={params} searchParams={searchParams} />
    </Suspense>
  );
}

async function Project({ params, searchParams }: PageProps<"/projects/[slug]">) {
  const { slug } = await params;
  const project = await getProject(slug);
  if (!project) notFound();
  const { created, updated } = await searchParams;

  return (
    <article className="mx-auto flex max-w-4xl flex-col gap-6">
      <JsonLd data={projectJsonLd(project)} />
      {(created || updated) && (
        <p role="status" className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200">
          {created ? "Your project is live! The problem submitter has been notified." : "Your changes have been saved."}
        </p>
      )}
      <p className="text-sm text-muted-foreground">
        A solution for:{" "}
        <Link href={`/problems/${project.problem.slug}`} className="font-medium text-primary hover:underline">
          {project.problem.title}
        </Link>
      </p>
      <header className="flex flex-col gap-3">
        <h1 className="text-3xl font-bold">{project.title}</h1>
        <Link href={`/students/${project.student.username}`} className="flex items-center gap-2 self-start hover:underline">
          <UserAvatar name={project.student.name} src={project.student.avatar_url} size={32} />
          <span className="text-sm">
            {project.student.name} <span className="text-muted-foreground">@{project.student.username}</span>
          </span>
        </Link>
        <p className="text-xs text-muted-foreground">Showcased {formatDate(project.created_at)}</p>
        <Suspense fallback={null}>
          <OwnerActions slug={project.slug} title={project.title} />
        </Suspense>
      </header>

      <div className="flex flex-wrap gap-2">
        {project.github_url && (
          <a href={project.github_url} target="_blank" rel="noopener noreferrer nofollow ugc" className={buttonVariants({ variant: "outline" })}>
            <CodeIcon /> Source code
          </a>
        )}
        {project.demo_url && (
          <a href={project.demo_url} target="_blank" rel="noopener noreferrer nofollow ugc" className={buttonVariants()}>
            <ExternalLinkIcon /> Live demo
          </a>
        )}
        {project.other_links.map((l) => (
          <a key={l.url} href={l.url} target="_blank" rel="noopener noreferrer nofollow ugc" className={buttonVariants({ variant: "ghost" })}>
            {l.label}
          </a>
        ))}
      </div>

      <Card>
        <CardContent>
          <p className="whitespace-pre-line leading-relaxed">{project.description}</p>
        </CardContent>
      </Card>

      {project.technologies.length > 0 && (
        <ul className="flex flex-wrap gap-1.5" aria-label="Technologies">
          {project.technologies.map((t) => (
            <li key={t}><Badge variant="secondary">{t}</Badge></li>
          ))}
        </ul>
      )}

      {project.media_urls.length > 0 && (
        <section aria-label="Screenshots" className="grid gap-4 sm:grid-cols-2">
          {project.media_urls.map((url, i) => (
            // External, user-supplied https images: no referrer is sent to the image host.
            // eslint-disable-next-line @next/next/no-img-element
            <img key={url} src={url} alt={`${project.title} screenshot ${i + 1}`} loading="lazy" referrerPolicy="no-referrer" className="w-full rounded-lg border object-cover" />
          ))}
        </section>
      )}
    </article>
  );
}

async function OwnerActions({ slug, title }: { slug: string; title: string }) {
  const session = await getSession();
  if (session?.user.role !== "student") return null;
  const token = await getAccessToken();
  const own = token ? await apiFetch<ProjectDetail>(`/projects/${slug}`, { token }).catch(() => null) : null;
  if (!own?.is_owner) return null;
  return (
    <div className="flex gap-2">
      <Link href={`/projects/${slug}/edit`} className={buttonVariants({ variant: "outline" })}>Edit</Link>
      <DeleteProjectButton slug={slug} title={title} />
    </div>
  );
}
