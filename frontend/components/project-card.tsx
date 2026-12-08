import Link from "next/link";

import { formatDate } from "@/components/problem-badges";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { ProjectSummary } from "@/lib/types";

export function ProjectCard({ project, showProblem = false }: { project: ProjectSummary; showProblem?: boolean }) {
  return (
    <Card className="relative h-full transition-shadow hover:shadow-md">
      <CardHeader>
        <CardTitle className="text-base">
          <Link href={`/projects/${project.slug}`} className="after:absolute after:inset-0">
            {project.title}
          </Link>
        </CardTitle>
        <CardDescription className="line-clamp-3">{project.excerpt}</CardDescription>
      </CardHeader>
      <CardContent className="mt-auto flex flex-col gap-2">
        {project.technologies.length > 0 && (
          <ul className="flex flex-wrap gap-1">
            {project.technologies.map((t) => (
              <li key={t}>
                <Badge variant="secondary">{t}</Badge>
              </li>
            ))}
          </ul>
        )}
        <p className="text-xs text-muted-foreground">
          {showProblem ? <>For: {project.problem.title} · </> : <>By {project.student.name} · </>}
          <time dateTime={project.created_at}>{formatDate(project.created_at)}</time>
        </p>
      </CardContent>
    </Card>
  );
}
