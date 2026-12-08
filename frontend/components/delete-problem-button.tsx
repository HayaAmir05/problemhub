"use client";

import { useTransition } from "react";
import { toast } from "sonner";

import { deleteProblem } from "@/app/problems/actions";
import { Button } from "@/components/ui/button";

export function DeleteProblemButton({ slug, title }: { slug: string; title: string }) {
  const [pending, startTransition] = useTransition();

  function onClick() {
    if (!window.confirm(`Delete "${title}"? Its AI analysis and showcased projects will be deleted too.`)) {
      return;
    }
    startTransition(async () => {
      const result = await deleteProblem(slug); // redirects on success
      if (result && !result.ok) toast.error(result.message);
    });
  }

  return (
    <Button variant="destructive" onClick={onClick} disabled={pending}>
      {pending ? "Deleting…" : "Delete"}
    </Button>
  );
}
