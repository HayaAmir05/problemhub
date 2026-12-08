import { SparklesIcon } from "lucide-react";

import { AnalysisContent } from "@/components/analysis-content";
import { AnalysisLive } from "@/components/analysis-live";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { Analysis } from "@/lib/types";

/**
 * "AI-generated analysis" block — always visually separate from the user's original problem.
 * Completed analyses are server-rendered (indexable); otherwise a client component polls/retries.
 */
export function AnalysisPanel({ slug, analysis }: { slug: string; analysis: Analysis | null }) {
  return (
    <Card className="border-dashed">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <SparklesIcon className="size-4 text-primary" aria-hidden="true" />
          AI-generated analysis
          <Badge variant="outline">AI</Badge>
        </CardTitle>
        <CardDescription>
          Generated automatically to help students get started. It may contain mistakes — always
          check the original problem and verify links yourself. Links are only shown when they
          were found by web search, so some analyses have none.
        </CardDescription>
      </CardHeader>
      <CardContent>
        {analysis?.status === "completed" ? (
          <AnalysisContent analysis={analysis} />
        ) : (
          <AnalysisLive slug={slug} initial={analysis} />
        )}
      </CardContent>
    </Card>
  );
}
