import Link from "next/link";
import { Suspense } from "react";

import { buttonVariants } from "@/components/ui/button";
import { UserMenu } from "@/components/user-menu";

export function Navbar() {
  return (
    <header className="border-b bg-background">
      <nav
        aria-label="Main"
        className="mx-auto flex h-14 w-full max-w-6xl items-center justify-between gap-4 px-4"
      >
        <Link href="/" className="text-lg font-semibold tracking-tight">
          Problem<span className="text-primary">Hub</span>
        </Link>
        <div className="flex items-center gap-1 sm:gap-2">
          <Link href="/problems" className={buttonVariants({ variant: "ghost" })}>
            Browse
          </Link>
          <Link
            href="/problems/new"
            className={buttonVariants({ variant: "ghost", className: "hidden sm:inline-flex" })}
          >
            Submit a Problem
          </Link>
          {/* Session is request data -> stream it in, keep the rest of the page static. */}
          <Suspense fallback={<div className="h-8 w-20 rounded-lg bg-muted" />}>
            <UserMenu />
          </Suspense>
        </div>
      </nav>
    </header>
  );
}
