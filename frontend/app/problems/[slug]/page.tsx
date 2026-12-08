import { CalendarIcon, UserIcon, WalletIcon } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { AnalysisPanel } from "@/components/analysis-panel";
import { DeleteProblemButton } from "@/components/delete-problem-button";
import { JsonLd } from "@/components/json-ld";
import { ComplexityBadge, formatBudget, formatDate } from "@/components/problem-badges";
import { ProjectCard } from "@/components/project-card";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { apiFetch } from "@/lib/api";
import { getProblem } from "@/lib/problems";
import { absoluteUrl, metaDescription, SITE_NAME } from "@/lib/seo";
import { getAccessToken, getSession } from "@/lib/session";
import type { ProblemDetail } from "@/lib/types";

// Public, server-rendered, indexable: metadata + OpenGraph + JSON-LD, listed in sitemap.xml.
// Hidden problems 404 for the public (cached data never contains them) -> not indexed.

export async function generateMetadata({ params }: PageProps<"/problems/[slug]">): Promise<Metadata> {
  const { slug } = await params;
  const problem = await getProblem(slug);
  if (!problem) return { title: "Problem not found", robots: { index: false } };
  const description = metaDescription(problem.analysis?.summary ?? problem.description);
  const url = `/problems/${problem.slug}`;
  return {
    title: problem.title,
    description,
    alternates: { canonical: url },
    openGraph: {
      siteName: SITE_NAME,
      type: "article",
      url,
      title: problem.title,
      description,
      publishedTime: problem.created_at,
      modifiedTime: problem.updated_at,
      section: problem.category.name,
    },
    twitter: { card: "summary", title: problem.title, description },
  };
}

function problemJsonLd(problem: ProblemDetail) {
  const url = absoluteUrl(`/problems/${problem.slug}`);
  return [
    {
      "@context": "https://schema.org",
      "@type": "CreativeWork",
      "@id": url,
      url,
      name: problem.title,
      description: metaDescription(problem.description, 500),
      abstract: problem.analysis?.summary ?? undefined,
      genre: problem.category.name,
      dateCreated: problem.created_at,
      dateModified: problem.updated_at,
      author: { "@type": "Person", name: problem.submitter.display_name },
      keywords: problem.analysis?.suggested_tech?.map((t) => t.name).join(", ") || undefined,
      // Each showcased project is a work based on this problem.
      workExample: problem.projects.map((p) => ({
        "@type": "SoftwareSourceCode",
        name: p.title,
        url: absoluteUrl(`/projects/${p.slug}`),
      })),
      isPartOf: { "@type": "WebSite", name: SITE_NAME, url: absoluteUrl("/") },
    },
    {
      "@context": "https://schema.org",
      "@type": "BreadcrumbList",
      itemListElement: [
        { "@type": "ListItem", position: 1, name: "Problems", item: absoluteUrl("/problems") },
        {
          "@type": "ListItem",
          position: 2,
          name: problem.category.name,
          item: absoluteUrl(`/problems?category=${problem.category.slug}`),
        },
        { "@type": "ListItem", position: 3, name: problem.title, item: url },
      ],
    },
  ];
}

export default function ProblemPage({ params, searchParams }: PageProps<"/problems/[slug]">) {
  return (
    <Suspense fallback={<div className="h-96 animate-pulse rounded-xl bg-muted" />}>
      <Problem params={params} searchParams={searchParams} />
    </Suspense>
  );
}

async function Problem({ params, searchParams }: PageProps<"/problems/[slug]">) {
  const { slug } = await params;
  const problem = await getProblem(slug);
  if (!problem) notFound();
  const { created, updated } = await searchParams;
  const budget = formatBudget(problem.estimated_budget, problem.budget_currency);

  return (
    <article className="mx-auto flex max-w-4xl flex-col gap-6">
      <JsonLd data={problemJsonLd(problem)} />
      {(created || updated) && (
        <p role="status" className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200">
          {created
            ? "Your problem has been posted! The AI analysis will appear below once it's ready."
            : "Your changes have been saved."}
        </p>
      )}

      <nav aria-label="Breadcrumb" className="text-sm text-muted-foreground">
        <Link href="/problems" className="hover:underline">
          Problems
        </Link>{" "}
        /{" "}
        <Link href={`/problems?category=${problem.category.slug}`} className="hover:underline">
          {problem.category.name}
        </Link>
      </nav>

      <header className="flex flex-col gap-3">
        <div className="flex flex-wrap gap-1.5">
          <Badge variant="outline">{problem.category.name}</Badge>
          <ComplexityBadge complexity={problem.analysis?.complexity ?? null} />
        </div>
        <h1 className="text-3xl font-bold leading-tight">{problem.title}</h1>
        <div className="flex flex-wrap gap-x-5 gap-y-1 text-sm text-muted-foreground">
          <span className="inline-flex items-center gap-1.5">
            <UserIcon className="size-4" aria-hidden="true" /> {problem.submitter.display_name}
          </span>
          <span className="inline-flex items-center gap-1.5">
            <CalendarIcon className="size-4" aria-hidden="true" />
            <time dateTime={problem.created_at}>{formatDate(problem.created_at)}</time>
          </span>
          {problem.wants_to_buy && (
            <span className="inline-flex items-center gap-1.5 text-foreground">
              <WalletIcon className="size-4" aria-hidden="true" />
              Interested in buying a solution{budget ? ` · budget ~${budget}` : ""}
            </span>
          )}
        </div>
        <Suspense fallback={null}>
          <ViewerActions slug={problem.slug} title={problem.title} />
        </Suspense>
      </header>

      <Card>
        <CardHeader>
          <CardDescription className="text-xs font-semibold uppercase tracking-wide">
            Submitted by the community
          </CardDescription>
        </CardHeader>
        <CardContent>
          {/* Plain text, React-escaped. Never rendered as HTML. */}
          <p className="whitespace-pre-line leading-relaxed">{problem.description}</p>
        </CardContent>
      </Card>

      <AnalysisPanel slug={problem.slug} analysis={problem.analysis} />

      <Card>
        <CardHeader>
          <CardTitle>Showcased projects ({problem.project_count})</CardTitle>
        </CardHeader>
        <CardContent>
          {problem.project_count === 0 ? (
            <p className="text-muted-foreground">No solutions yet — be the first to build one!</p>
          ) : (
            <ul className="grid gap-4 sm:grid-cols-2">
              {problem.projects.map((p) => (
                <li key={p.slug}>
                  <ProjectCard project={p} />
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </article>
  );
}

/** Per-viewer buttons. Rendered at request time, outside the cached problem data. */
async function ViewerActions({ slug, title }: { slug: string; title: string }) {
  const session = await getSession();
  if (!session) {
    return (
      <Link href={`/login?callbackUrl=/problems/${slug}`} className={buttonVariants({ className: "self-start" })}>
        Sign in to showcase your project
      </Link>
    );
  }
  // Ask the backend (with the user's token) whether this viewer owns the problem.
  const token = await getAccessToken();
  const own = token
    ? await apiFetch<ProblemDetail>(`/problems/${slug}`, { token }).catch(() => null)
    : null;
  if (own?.is_owner) {
    return (
      <div className="flex gap-2">
        <Link href={`/problems/${slug}/edit`} className={buttonVariants({ variant: "outline" })}>
          Edit
        </Link>
        <DeleteProblemButton slug={slug} title={title} />
      </div>
    );
  }
  if (session.user.role === "student") {
    return (
      <Link href={`/problems/${slug}/showcase`} className={buttonVariants({ className: "self-start" })}>
        Showcase Your Project
      </Link>
    );
  }
  return null;
}
