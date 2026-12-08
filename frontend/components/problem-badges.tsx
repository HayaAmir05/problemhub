import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import type { AnalysisStatus, Complexity } from "@/lib/types";

const COMPLEXITY_STYLE: Record<Complexity, string> = {
  easy: "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300",
  medium: "bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-300",
  hard: "bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300",
};

export function ComplexityBadge({ complexity }: { complexity: Complexity | null }) {
  if (!complexity) return null;
  return (
    <Badge className={cn("capitalize", COMPLEXITY_STYLE[complexity])}>{complexity}</Badge>
  );
}

const STATUS_LABEL: Record<AnalysisStatus, string> = {
  pending: "Analysis queued",
  processing: "Analysing…",
  completed: "Analysis ready",
  failed: "Analysis failed",
};

export function AnalysisStatusBadge({ status }: { status: AnalysisStatus | null }) {
  if (!status) return null;
  return (
    <Badge variant={status === "failed" ? "destructive" : status === "completed" ? "secondary" : "outline"}>
      {STATUS_LABEL[status]}
    </Badge>
  );
}

export function formatBudget(amount: string | null, currency: string): string | null {
  if (amount === null) return null;
  try {
    return new Intl.NumberFormat("en", { style: "currency", currency, maximumFractionDigits: 2 }).format(
      Number(amount),
    );
  } catch {
    return `${currency} ${amount}`;
  }
}

export function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString("en", { day: "numeric", month: "short", year: "numeric" });
}
