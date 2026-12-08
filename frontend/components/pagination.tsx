import Link from "next/link";

import { buttonVariants } from "@/components/ui/button";

/** Server-rendered pagination links (crawlable, works without JavaScript). */
export function Pagination({
  page,
  total,
  pageSize,
  hrefFor,
}: {
  page: number;
  total: number;
  pageSize: number;
  hrefFor: (page: number) => string;
}) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  if (pages <= 1) return null;
  return (
    <nav aria-label="Pagination" className="flex items-center justify-center gap-3">
      {page > 1 ? (
        <Link href={hrefFor(page - 1)} rel="prev" className={buttonVariants({ variant: "outline" })}>
          ← Previous
        </Link>
      ) : (
        <span className={buttonVariants({ variant: "outline", className: "pointer-events-none opacity-50" })}>
          ← Previous
        </span>
      )}
      <span className="text-sm text-muted-foreground">
        Page {page} of {pages}
      </span>
      {page < pages ? (
        <Link href={hrefFor(page + 1)} rel="next" className={buttonVariants({ variant: "outline" })}>
          Next →
        </Link>
      ) : (
        <span className={buttonVariants({ variant: "outline", className: "pointer-events-none opacity-50" })}>
          Next →
        </span>
      )}
    </nav>
  );
}
