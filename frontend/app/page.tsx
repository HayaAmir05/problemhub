import { FolderGitIcon, LightbulbIcon, SparklesIcon } from "lucide-react";
import Link from "next/link";
import { connection } from "next/server";
import { Suspense } from "react";

import { ProblemCard } from "@/components/problem-card";
import { SearchBar } from "@/components/search-bar";
import { buttonVariants } from "@/components/ui/button";
import { getProblems } from "@/lib/problems";

const STEPS = [
  {
    icon: LightbulbIcon,
    title: "1. Share a problem",
    text: "Anyone can post a real problem they face — at home, at work, in their community.",
  },
  {
    icon: SparklesIcon,
    title: "2. AI explains it",
    text: "Each problem gets an AI analysis: possible solutions, tech stack, complexity and existing products.",
  },
  {
    icon: FolderGitIcon,
    title: "3. Students build it",
    text: "CS/IT students pick a problem for their semester project or FYP and showcase the result.",
  },
];

export default function Home() {
  return (
    <div className="flex flex-col gap-16">
      <section className="flex flex-col items-center gap-6 py-10 text-center">
        <h1 className="max-w-2xl text-4xl font-bold tracking-tight sm:text-5xl">
          Turn real problems into real projects
        </h1>
        <p className="max-w-xl text-lg text-muted-foreground">
          People share problems they face every day. Students pick one, build a solution, and showcase it.
        </p>
        <div className="w-full max-w-xl">
          <SearchBar size="lg" />
        </div>
        <div className="flex flex-wrap justify-center gap-3">
          <Link href="/problems" className={buttonVariants({ size: "lg" })}>Browse problems</Link>
          <Link href="/problems/new" className={buttonVariants({ size: "lg", variant: "outline" })}>Submit a problem</Link>
        </div>
      </section>

      <section aria-labelledby="latest" className="flex flex-col gap-4">
        <div className="flex items-center justify-between">
          <h2 id="latest" className="text-2xl font-semibold">Latest problems</h2>
          <Link href="/problems" className="text-sm text-primary hover:underline">See all →</Link>
        </div>
        <Suspense fallback={<div className="h-48 animate-pulse rounded-xl bg-muted" />}>
          <LatestProblems />
        </Suspense>
      </section>

      <section aria-labelledby="how" className="flex flex-col gap-6">
        <h2 id="how" className="text-center text-2xl font-semibold">How it works</h2>
        <ol className="grid gap-6 sm:grid-cols-3">
          {STEPS.map(({ icon: Icon, title, text }) => (
            <li key={title} className="flex flex-col items-center gap-2 rounded-xl border p-6 text-center">
              <Icon className="size-8 text-primary" aria-hidden="true" />
              <h3 className="font-semibold">{title}</h3>
              <p className="text-sm text-muted-foreground">{text}</p>
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}

async function LatestProblems() {
  // Request time, not build time: the API isn't running while the Docker image is built.
  await connection();
  const data = await getProblems({ page: 1 });
  if (data.items.length === 0) {
    return <p className="text-muted-foreground">No problems yet — be the first to post one!</p>;
  }
  return (
    <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {data.items.slice(0, 6).map((p) => (
        <li key={p.slug}><ProblemCard problem={p} /></li>
      ))}
    </ul>
  );
}
