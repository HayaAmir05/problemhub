import { FolderGitIcon } from "lucide-react";
import Link from "next/link";

import { ComplexityBadge, formatDate } from "@/components/problem-badges";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { ProblemListItem } from "@/lib/types";

export function ProblemCard({ problem }: { problem: ProblemListItem }) {
  return (
    <Card className="relative h-full transition-shadow hover:shadow-md">
      <CardHeader>
        <div className="flex flex-wrap items-center gap-1.5">
          <Badge variant="outline">{problem.category.name}</Badge>
          <ComplexityBadge complexity={problem.complexity} />
        </div>
        <CardTitle className="text-base leading-snug">
          {/* Whole card is clickable via the stretched link. */}
          <Link href={`/problems/${problem.slug}`} className="after:absolute after:inset-0">
            {problem.title}
          </Link>
        </CardTitle>
        <CardDescription className="line-clamp-3">{problem.excerpt}</CardDescription>
      </CardHeader>
      <CardContent className="mt-auto flex items-center justify-between text-xs text-muted-foreground">
        <span className="inline-flex items-center gap-1">
          <FolderGitIcon className="size-3.5" aria-hidden="true" />
          {problem.project_count} {problem.project_count === 1 ? "project" : "projects"}
        </span>
        <time dateTime={problem.created_at}>{formatDate(problem.created_at)}</time>
      </CardContent>
    </Card>
  );
}
