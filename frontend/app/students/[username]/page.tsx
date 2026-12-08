import { ExternalLinkIcon, GraduationCapIcon } from "lucide-react";
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { JsonLd } from "@/components/json-ld";
import { ProjectCard } from "@/components/project-card";
import { UserAvatar } from "@/components/user-avatar";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { absoluteUrl, metaDescription, SITE_NAME } from "@/lib/seo";
import { getStudent } from "@/lib/students";
import type { PublicStudent } from "@/lib/types";

// Public, server-rendered, indexable: metadata + OpenGraph + JSON-LD, listed in sitemap.xml.

export async function generateMetadata({
  params,
}: PageProps<"/students/[username]">): Promise<Metadata> {
  const { username } = await params;
  const student = await getStudent(username);
  if (!student) return { title: "Student not found", robots: { index: false } };
  const title = `${student.name} (@${student.username})`;
  const description = metaDescription(
    student.bio ?? `${student.name}'s student profile and projects on ProblemHub.`,
  );
  const url = `/students/${student.username}`;
  return {
    title,
    description,
    alternates: { canonical: url },
    openGraph: { siteName: SITE_NAME, type: "profile", url, title, description, username: student.username },
    twitter: { card: "summary", title, description },
  };
}

function studentJsonLd(student: PublicStudent) {
  const url = absoluteUrl(`/students/${student.username}`);
  const sameAs = [student.github_url, student.portfolio_url].filter((u): u is string => !!u);
  return {
    "@context": "https://schema.org",
    "@type": "ProfilePage",
    url,
    dateCreated: student.member_since,
    mainEntity: {
      "@type": "Person",
      name: student.name,
      alternateName: `@${student.username}`,
      description: student.bio ?? undefined,
      image: student.avatar_url ?? undefined,
      alumniOf: student.university
        ? { "@type": "CollegeOrUniversity", name: student.university }
        : undefined,
      knowsAbout: student.skills.length ? student.skills : undefined,
      sameAs: sameAs.length ? sameAs : undefined,
    },
  };
}

export default function StudentPage({ params }: PageProps<"/students/[username]">) {
  return (
    <Suspense fallback={<div className="h-64 animate-pulse rounded-xl bg-muted" />}>
      <StudentProfile params={params} />
    </Suspense>
  );
}

async function StudentProfile({ params }: Pick<PageProps<"/students/[username]">, "params">) {
  const { username } = await params;
  const student = await getStudent(username);
  if (!student) notFound();

  const memberSince = new Date(student.member_since).toLocaleDateString("en", {
    month: "long",
    year: "numeric",
  });

  return (
    <article className="mx-auto flex max-w-3xl flex-col gap-6">
      <JsonLd data={studentJsonLd(student)} />
      <header className="flex flex-col gap-4 sm:flex-row sm:items-center">
        <UserAvatar name={student.name} src={student.avatar_url} size={80} />
        <div className="flex flex-col gap-1">
          <h1 className="text-3xl font-bold">{student.name}</h1>
          <p className="text-muted-foreground">@{student.username}</p>
          {(student.degree || student.university) && (
            <p className="flex items-center gap-1.5 text-sm">
              <GraduationCapIcon className="size-4" aria-hidden="true" />
              {[student.degree, student.university].filter(Boolean).join(" · ")}
            </p>
          )}
        </div>
      </header>

      {student.bio && <p className="whitespace-pre-line text-lg">{student.bio}</p>}

      {student.skills.length > 0 && (
        <section aria-labelledby="skills-heading" className="flex flex-col gap-2">
          <h2 id="skills-heading" className="text-sm font-semibold uppercase text-muted-foreground">
            Skills
          </h2>
          <ul className="flex flex-wrap gap-1.5">
            {student.skills.map((skill) => (
              <li key={skill}>
                <Badge variant="secondary">{skill}</Badge>
              </li>
            ))}
          </ul>
        </section>
      )}

      {(student.github_url || student.portfolio_url) && (
        <div className="flex flex-wrap gap-4 text-sm">
          {student.github_url && <ExternalLink href={student.github_url}>GitHub</ExternalLink>}
          {student.portfolio_url && <ExternalLink href={student.portfolio_url}>Portfolio</ExternalLink>}
        </div>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Showcased projects</CardTitle>
        </CardHeader>
        <CardContent>
          {student.projects.length === 0 ? (
            <p className="text-muted-foreground">No projects showcased yet.</p>
          ) : (
            <ul className="grid gap-4 sm:grid-cols-2">
              {student.projects.map((p) => (
                <li key={p.slug}>
                  <ProjectCard project={p} showProblem />
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>

      <p className="text-xs text-muted-foreground">Member since {memberSince}</p>
    </article>
  );
}

function ExternalLink({ href, children }: { href: string; children: React.ReactNode }) {
  // User-supplied URLs: validated http(s) on the backend; never pass referrer or SEO weight.
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer nofollow ugc"
      className="inline-flex items-center gap-1 text-primary underline-offset-4 hover:underline"
    >
      {children}
      <ExternalLinkIcon className="size-3.5" aria-hidden="true" />
    </a>
  );
}
