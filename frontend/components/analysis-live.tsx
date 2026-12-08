"use client";

import { useEffect, useState, useTransition } from "react";
import { toast } from "sonner";

import { retryAnalysis } from "@/app/problems/actions";
import { AnalysisContent } from "@/components/analysis-content";
import { Button } from "@/components/ui/button";
import type { Analysis } from "@/lib/types";

const POLL_MS = 3000;
const MAX_POLLS = 40; // ~2 minutes (spec)

/**
 * Pending/processing: polls the analysis every 3 s and shows it as soon as it is ready.
 * Failed: shows the error and a Retry button (owner or students; backend enforces it).
 */
export function AnalysisLive({ slug, initial }: { slug: string; initial: Analysis | null }) {
  const [analysis, setAnalysis] = useState<Analysis | null>(initial);
  const [polls, setPolls] = useState(0);
  const [pending, startTransition] = useTransition();
  const status = analysis?.status ?? "pending";
  const waiting = status === "pending" || status === "processing";

  useEffect(() => {
    if (!waiting || polls >= MAX_POLLS) return;
    const timer = setTimeout(async () => {
      try {
        const res = await fetch(`/api/analysis/${slug}`, { cache: "no-store" });
        if (res.ok) setAnalysis((await res.json()) as Analysis);
      } catch {
        // network hiccup: try again on the next tick
      }
      setPolls((n) => n + 1);
    }, POLL_MS);
    return () => clearTimeout(timer);
  }, [slug, waiting, polls]);

  function retry() {
    startTransition(async () => {
      const result = await retryAnalysis(slug);
      if (!result.ok) {
        toast.error(result.message);
        return;
      }
      toast.success("Analysis restarted");
      setAnalysis(result.analysis);
      setPolls(0);
    });
  }

  if (analysis?.status === "completed") return <AnalysisContent analysis={analysis} />;

  if (status === "failed") {
    return (
      <div className="flex flex-col items-start gap-3" role="alert">
        <p className="text-sm text-destructive">Analysis failed{analysisError(analysis)}</p>
        <Button variant="outline" onClick={retry} disabled={pending}>
          {pending ? "Retrying…" : "Retry analysis"}
        </Button>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-2" aria-live="polite" aria-busy={waiting}>
      <p className="text-sm font-medium">
        {polls >= MAX_POLLS
          ? "The analysis is taking longer than usual. Refresh the page later to see it."
          : status === "processing"
            ? "AI is analysing this problem and searching the web…"
            : "Analysis in progress…"}
      </p>
      <div className="h-3 w-3/4 animate-pulse rounded bg-muted" />
      <div className="h-3 w-2/3 animate-pulse rounded bg-muted" />
      <div className="h-3 w-1/2 animate-pulse rounded bg-muted" />
    </div>
  );
}

function analysisError(analysis: Analysis | null): string {
  return analysis?.error ? `: ${analysis.error}` : ".";
}
