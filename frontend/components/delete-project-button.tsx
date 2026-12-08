"use client";

import { useTransition } from "react";
import { toast } from "sonner";

import { deleteProject } from "@/app/projects/actions";
import { Button } from "@/components/ui/button";

export function DeleteProjectButton({ slug, title }: { slug: string; title: string }) {
  const [pending, startTransition] = useTransition();
  return (
    <Button
      variant="destructive"
      disabled={pending}
      onClick={() => {
        if (!window.confirm(`Delete your project "${title}"?`)) return;
        startTransition(async () => {
          const result = await deleteProject(slug); // redirects on success
          if (result && !result.ok) toast.error(result.message);
        });
      }}
    >
      {pending ? "Deleting…" : "Delete"}
    </Button>
  );
}
