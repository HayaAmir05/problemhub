import Link from "next/link";

import { signOutAction } from "@/app/actions";
import { Button, buttonVariants } from "@/components/ui/button";
import { getSession } from "@/lib/session";

/** Right side of the navbar: "Sign in" or the signed-in user's links. Server component. */
export async function UserMenu() {
  const session = await getSession();

  if (!session) {
    return (
      <Link href="/login" className={buttonVariants()}>
        Sign in
      </Link>
    );
  }

  const { name, role } = session.user;
  return (
    <div className="flex items-center gap-1 sm:gap-2">
      {role && (
        <>
          <Link href="/dashboard" className={buttonVariants({ variant: "ghost" })}>
            Dashboard
          </Link>
          <Link
            href="/settings"
            className={buttonVariants({ variant: "ghost", className: "hidden sm:inline-flex" })}
          >
            Settings
          </Link>
        </>
      )}
      <span
        className="hidden max-w-40 truncate text-sm text-muted-foreground md:inline"
        title={name ?? undefined}
      >
        {name}
      </span>
      <form action={signOutAction}>
        <Button type="submit" variant="outline">
          Sign out
        </Button>
      </form>
    </div>
  );
}
