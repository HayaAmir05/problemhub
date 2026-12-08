import type { Metadata } from "next";
import { connection } from "next/server";
import { Suspense } from "react";

import { signInWithGoogle, signInWithMockGoogle } from "@/app/login/actions";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { getAuthMode, safeCallbackUrl } from "@/lib/auth-config";

export const metadata: Metadata = {
  title: "Sign in",
  robots: { index: false, follow: false },
};

const ERRORS: Record<string, string> = {
  AccessDenied: "Sign-in was rejected. Please try again with a verified Google account.",
  CredentialsSignin: "Please enter a valid email and name.",
  OAuthCallbackError: "Google sign-in was cancelled or failed. Please try again.",
  Configuration: "Sign-in is not configured correctly. Please contact the site owner.",
};

export default function LoginPage({ searchParams }: PageProps<"/login">) {
  return (
    <div className="mx-auto max-w-sm py-10">
      <Card>
        <CardHeader>
          <CardTitle className="text-xl">Sign in to ProblemHub</CardTitle>
          <CardDescription>Post problems or showcase your projects.</CardDescription>
        </CardHeader>
        <CardContent>
          <Suspense fallback={<div className="h-24 animate-pulse rounded-lg bg-muted" />}>
            <LoginOptions searchParams={searchParams} />
          </Suspense>
        </CardContent>
      </Card>
    </div>
  );
}

async function LoginOptions({ searchParams }: Pick<PageProps<"/login">, "searchParams">) {
  await connection(); // auth mode comes from env at request time
  const params = await searchParams;
  const callbackUrl = safeCallbackUrl(params.callbackUrl);
  const errorCode = typeof params.error === "string" ? params.error : undefined;
  const mode = getAuthMode();

  return (
    <div className="flex flex-col gap-4">
      {errorCode && (
        <p role="alert" className="rounded-lg bg-destructive/10 p-3 text-sm text-destructive">
          {ERRORS[errorCode] ?? "Sign-in failed. Please try again."}
        </p>
      )}

      {mode === "google" ? (
        <form action={signInWithGoogle}>
          <input type="hidden" name="callbackUrl" value={callbackUrl} />
          <Button type="submit" size="lg" className="w-full">
            <GoogleIcon /> Sign in with Google
          </Button>
        </form>
      ) : (
        <form action={signInWithMockGoogle} className="flex flex-col gap-3">
          <p className="rounded-lg bg-amber-100 p-3 text-sm text-amber-900 dark:bg-amber-950 dark:text-amber-200">
            <strong>Mock Google mode (development).</strong> No Google account needed — enter
            any email to sign in as that user.
          </p>
          <input type="hidden" name="callbackUrl" value={callbackUrl} />
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="email">Email</Label>
            <Input id="email" name="email" type="email" required maxLength={254} placeholder="ali@example.com" />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="name">Name</Label>
            <Input id="name" name="name" required maxLength={100} placeholder="Ali Khan" />
          </div>
          <Button type="submit" size="lg">
            Continue with mock Google
          </Button>
        </form>
      )}
    </div>
  );
}

function GoogleIcon() {
  return (
    <svg aria-hidden="true" viewBox="0 0 24 24" className="size-4">
      <path fill="#EA4335" d="M12 10.2v3.9h5.5c-.2 1.3-1.6 3.9-5.5 3.9-3.3 0-6-2.7-6-6.1s2.7-6.1 6-6.1c1.9 0 3.1.8 3.8 1.5l2.6-2.5C16.8 3.3 14.6 2.3 12 2.3 6.6 2.3 2.3 6.6 2.3 12s4.3 9.7 9.7 9.7c5.6 0 9.3-3.9 9.3-9.5 0-.6-.1-1.1-.2-1.6H12z" />
    </svg>
  );
}
