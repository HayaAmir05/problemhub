import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { Pagination } from "@/components/pagination";
import { ProblemCard } from "@/components/problem-card";
import { SearchBar } from "@/components/search-bar";
import { buttonVariants } from "@/components/ui/button";
import { getCategories, getProblems } from "@/lib/problems";
import { cn } from "@/lib/utils";

export const metadata: Metadata = {
  title: "Browse problems",
  description: "Real-world problems posted by people, waiting for student-built solutions.",
  alternates: { canonical: "/problems" },
};

const COMPLEXITIES = ["easy", "medium", "hard"] as const;
const SORTS = { newest: "Newest", projects: "Most projects", relevance: "Best match" } as const;

export default function ProblemsPage({ searchParams }: PageProps<"/problems">) {
  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-3xl font-bold">Browse problems</h1>
        <p className="text-muted-foreground">Pick a real problem for your semester project or FYP.</p>
      </div>
      <Suspense fallback={<div className="h-96 animate-pulse rounded-xl bg-muted" />}>
        <ProblemList searchParams={searchParams} />
      </Suspense>
    </div>
  );
}

function one(value: string | string[] | undefined): string | undefined {
  const v = Array.isArray(value) ? value[0] : value;
  return v?.trim() || undefined;
}

async function ProblemList({ searchParams }: Pick<PageProps<"/problems">, "searchParams">) {
  const params = await searchParams;
  const categories = await getCategories();
  // Only pass known values to the API; anything else is ignored.
  const q = one(params.q)?.slice(0, 200);
  const category = categories.find((c) => c.slug === one(params.category))?.slug;
  const complexity = COMPLEXITIES.find((c) => c === one(params.complexity));
  const sortParam = one(params.sort);
  const sort = sortParam && sortParam in SORTS ? (sortParam as keyof typeof SORTS) : undefined;
  const page = Math.min(Math.max(Number.parseInt(one(params.page) ?? "1", 10) || 1, 1), 1000);
  const data = await getProblems({ page, q, category, complexity, sort });

  const href = (over: Record<string, string | number | undefined>) => {
    const merged = { q, category, complexity, sort, ...over };
    const qs = new URLSearchParams();
    for (const [k, v] of Object.entries(merged)) if (v && !(k === "page" && String(v) === "1")) qs.set(k, String(v));
    const s = qs.toString();
    return s ? `/problems?${s}` : "/problems";
  };
  const activeSort = sort ?? (q ? "relevance" : "newest");

  return (
    <>
      <SearchBar defaultValue={q} hidden={{ category, complexity }} />

      <div className="flex flex-col gap-3">
        <nav aria-label="Categories" className="flex flex-wrap gap-2">
          <Chip href={href({ category: undefined, page: undefined })} active={!category}>All categories</Chip>
          {categories.map((c) => (
            <Chip key={c.slug} href={href({ category: c.slug, page: undefined })} active={category === c.slug}>
              {c.name}
            </Chip>
          ))}
        </nav>
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <span className="text-muted-foreground">Complexity:</span>
          <Chip href={href({ complexity: undefined, page: undefined })} active={!complexity}>Any</Chip>
          {COMPLEXITIES.map((c) => (
            <Chip key={c} href={href({ complexity: c, page: undefined })} active={complexity === c}>
              <span className="capitalize">{c}</span>
            </Chip>
          ))}
          <span className="ml-auto text-muted-foreground">Sort:</span>
          {(Object.keys(SORTS) as (keyof typeof SORTS)[])
            .filter((s) => s !== "relevance" || q)
            .map((s) => (
              <Chip key={s} href={href({ sort: s, page: undefined })} active={activeSort === s}>
                {SORTS[s]}
              </Chip>
            ))}
        </div>
      </div>

      {data.items.length === 0 ? (
        <div className="flex flex-col items-center gap-3 rounded-xl border border-dashed p-12 text-center">
          <p className="text-lg font-medium">{q ? `No problems match “${q}”` : "No problems here yet"}</p>
          <p className="text-muted-foreground">
            Try different keywords or fewer filters — or post the problem yourself.
          </p>
          <div className="flex gap-2">
            <Link href="/problems" className={buttonVariants({ variant: "outline" })}>Clear filters</Link>
            <Link href="/problems/new" className={buttonVariants()}>Submit a problem</Link>
          </div>
        </div>
      ) : (
        <>
          <p className="text-sm text-muted-foreground" aria-live="polite">
            {data.total} {data.total === 1 ? "problem" : "problems"}
            {q ? <> for “{q}”</> : null}
          </p>
          <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {data.items.map((p) => (
              <li key={p.slug}><ProblemCard problem={p} /></li>
            ))}
          </ul>
          <Pagination page={data.page} total={data.total} pageSize={data.page_size} hrefFor={(p) => href({ page: p })} />
        </>
      )}
    </>
  );
}

function Chip({ href, active, children }: { href: string; active: boolean; children: React.ReactNode }) {
  return (
    <Link
      href={href}
      aria-current={active ? "page" : undefined}
      className={cn(buttonVariants({ variant: active ? "default" : "outline", size: "sm" }), "rounded-full")}
    >
      {children}
    </Link>
  );
}
