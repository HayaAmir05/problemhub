import { ExternalLinkIcon } from "lucide-react";

import { ComplexityBadge } from "@/components/problem-badges";
import { Badge } from "@/components/ui/badge";
import type { Analysis } from "@/lib/types";

/**
 * Renders a completed AI analysis. AI output is UNTRUSTED: everything is rendered as plain text
 * (React escapes it); there is no HTML/markdown injection. Links must be http(s).
 * Usable from server and client components.
 */
export function AnalysisContent({ analysis }: { analysis: Analysis }) {
  return (
    <div className="flex flex-col gap-6">
      {analysis.summary && (
        <Section title="Summary">
          <p className="whitespace-pre-line leading-relaxed">{analysis.summary}</p>
        </Section>
      )}

      {analysis.complexity && (
        <Section title="Complexity">
          <div className="flex flex-wrap items-center gap-2">
            <ComplexityBadge complexity={analysis.complexity} />
            {analysis.complexity_reason && (
              <span className="text-sm text-muted-foreground">{analysis.complexity_reason}</span>
            )}
          </div>
        </Section>
      )}

      {!!analysis.possible_solutions?.length && (
        <Section title="Possible solutions">
          <ul className="grid gap-3 sm:grid-cols-2">
            {analysis.possible_solutions.map((s, i) => (
              <li key={i} className="rounded-lg border p-3">
                <p className="font-medium">{s.title}</p>
                <p className="text-sm text-muted-foreground">{s.description}</p>
              </li>
            ))}
          </ul>
        </Section>
      )}

      {!!analysis.suggested_tech?.length && (
        <Section title="Suggested technologies">
          <ul className="flex flex-wrap gap-2">
            {analysis.suggested_tech.map((t, i) => (
              <li key={i} title={t.purpose}>
                <Badge variant="secondary">
                  {t.name}
                  <span className="font-normal text-muted-foreground"> · {t.purpose}</span>
                </Badge>
              </li>
            ))}
          </ul>
        </Section>
      )}

      {analysis.implementation_approach && (
        <Section title="Implementation approach">
          <Steps text={analysis.implementation_approach} />
        </Section>
      )}

      {!!analysis.existing_solutions?.length && (
        <Section title="Existing solutions">
          <ul className="flex flex-col gap-2">
            {analysis.existing_solutions.map((s, i) => (
              <li key={i}>
                <SafeLink href={s.url}>{s.name}</SafeLink>
                <span className="text-sm text-muted-foreground"> — {s.description}</span>
              </li>
            ))}
          </ul>
        </Section>
      )}

      {!!analysis.resources?.length && (
        <Section title="Useful resources">
          <ul className="flex flex-col gap-1">
            {analysis.resources.map((r, i) => (
              <li key={i}>
                <SafeLink href={r.url}>{r.title}</SafeLink>
              </li>
            ))}
          </ul>
        </Section>
      )}
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="flex flex-col gap-2">
      <h3 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">{title}</h3>
      {children}
    </section>
  );
}

/** "1. Do X\n2. Do Y" -> ordered list. Markdown symbols are stripped, never interpreted. */
function Steps({ text }: { text: string }) {
  const clean = (s: string) => s.replace(/\*\*|__|`/g, "").trim();
  const lines = text.split("\n").map((l) => l.trim()).filter(Boolean);
  const steps = lines.filter((l) => /^\d+[.)]\s+/.test(l));
  if (steps.length < 2) return <p className="whitespace-pre-line">{clean(text)}</p>;
  return (
    <ol className="flex list-decimal flex-col gap-1.5 pl-5">
      {steps.map((s, i) => (
        <li key={i}>{clean(s.replace(/^\d+[.)]\s+/, ""))}</li>
      ))}
    </ol>
  );
}

function SafeLink({ href, children }: { href: string; children: React.ReactNode }) {
  if (!/^https?:\/\//i.test(href)) return <span>{children}</span>;
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer nofollow ugc"
      className="inline-flex items-center gap-1 font-medium text-primary underline-offset-4 hover:underline"
    >
      {children}
      <ExternalLinkIcon className="size-3" aria-hidden="true" />
    </a>
  );
}
