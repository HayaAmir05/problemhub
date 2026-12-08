import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import { Suspense } from "react";

import { saveNotifications } from "@/app/settings/actions";
import { ProfileForm } from "@/components/profile-form";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiError, apiFetch } from "@/lib/api";
import { getAccessToken } from "@/lib/session";
import type { Me } from "@/lib/types";

export const metadata: Metadata = { title: "Settings", robots: { index: false } };

export default function SettingsPage({ searchParams }: PageProps<"/settings">) {
  return (
    <div className="mx-auto flex max-w-2xl flex-col gap-6">
      <Suspense fallback={<div className="h-96 animate-pulse rounded-xl bg-muted" />}>
        <Settings searchParams={searchParams} />
      </Suspense>
    </div>
  );
}

async function Settings({ searchParams }: Pick<PageProps<"/settings">, "searchParams">) {
  const token = await getAccessToken();
  if (!token) redirect("/login?callbackUrl=/settings");

  let me: Me;
  try {
    me = await apiFetch<Me>("/me", { token });
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) redirect("/login?callbackUrl=/settings");
    throw error;
  }
  if (!me.role) redirect("/onboarding");

  const params = await searchParams;
  const isSetup = params.welcome === "1" && !me.student_profile;
  const profile = me.student_profile;

  return (
    <>
      <div>
        <h1 className="text-2xl font-bold">{isSetup ? "Set up your student profile" : "Settings"}</h1>
        {isSetup && (
          <p className="text-muted-foreground">
            Your profile is public so problem submitters can see who built their solution.
          </p>
        )}
      </div>

      {me.role === "student" && (
        <Card>
          <CardHeader>
            <CardTitle>Student profile</CardTitle>
            <CardDescription>
              {profile ? (
                <>
                  Public page:{" "}
                  <Link className="text-primary underline-offset-4 hover:underline" href={`/students/${profile.username}`}>
                    /students/{profile.username}
                  </Link>
                </>
              ) : (
                "Shown on your public page and next to your projects."
              )}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ProfileForm
              isSetup={isSetup}
              defaultValues={{
                name: me.name,
                username: profile?.username ?? "",
                bio: profile?.bio ?? "",
                university: profile?.university ?? "",
                degree: profile?.degree ?? "",
                skills: profile?.skills ?? [],
                github_url: profile?.github_url ?? "",
                portfolio_url: profile?.portfolio_url ?? "",
              }}
            />
          </CardContent>
        </Card>
      )}

      {!isSetup && (
        <Card>
          <CardHeader>
            <CardTitle>Email notifications</CardTitle>
            <CardDescription>
              Get an email when a student showcases a project for one of your problems.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form action={saveNotifications} className="flex flex-col gap-3">
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  name="email_notifications"
                  defaultChecked={me.email_notifications}
                  className="size-4 accent-primary"
                />
                Send me email notifications
              </label>
              <div className="flex items-center gap-3">
                <Button type="submit" variant="outline">
                  Save
                </Button>
                {params.saved === "notifications" && (
                  <span role="status" className="text-sm text-muted-foreground">
                    Saved.
                  </span>
                )}
                {params.error === "notifications" && (
                  <span role="alert" className="text-sm text-destructive">
                    Could not save. Try again.
                  </span>
                )}
              </div>
            </form>
          </CardContent>
        </Card>
      )}
    </>
  );
}
