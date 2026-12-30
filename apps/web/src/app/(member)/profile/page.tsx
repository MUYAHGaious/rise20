import type { Metadata } from "next";
import { Emblem, LEVEL_EMBLEM } from "@/components/brand/Emblem";
import { AvatarUploader } from "@/components/profile/AvatarUploader";
import { AutoJoinForm, Blocks, ChangePassword, CloseAccount, DetailsForm, EmailPreferences, PrivacyForm, Sessions } from "@/components/profile/ProfileForms";
import { LottiePlayer } from "@/components/ui/LottiePlayer";
import { Card } from "@/components/ui/layout";
import { requireMember } from "@/lib/api/server";

export const metadata: Metadata = { title: "Profile" };

export default async function ProfilePage() {
  const { api, me } = await requireMember();
  const [{ data: privacy }, { data: sessions }, { data: prefs }, { data: blocks }] = await Promise.all([
    api.GET("/api/v1/me/privacy"),
    api.GET("/api/v1/auth/sessions"),
    api.GET("/api/v1/me/notification-preferences"),
    api.GET("/api/v1/blocks"),
  ]);
  return (
    <>
      <h1 className="sr-only">Profile</h1>
      <section aria-label="Your account" className="mb-6 grid gap-4 sm:flex sm:items-center sm:justify-between">
        <div className="flex min-w-0 flex-1 items-center gap-4">
          <div className="min-w-0 flex-1">
            <AvatarUploader me={me} />
            <p className="mt-3 truncate font-display text-3xl font-bold tracking-tight">{me.display_name}</p>
            <p className="truncate text-muted">
              @{me.username}
              {me.level ? `, ${me.level.display_name} level` : ""}
            </p>
          </div>
        </div>
        <Emblem name={LEVEL_EMBLEM[me.level?.code ?? ""] ?? "star"} size={56} className="hidden sm:block" />
      </section>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Personal details">
          <DetailsForm me={me} />
        </Card>
        <Card title="Board auto-join">
          <AutoJoinForm me={me} />
        </Card>
        <Card title="Privacy and contact sharing">
          <div className="mb-4 flex items-center gap-3 rounded-2xl bg-surface/60 px-3 py-2">
            <LottiePlayer name="security-shield" loop className="size-12 shrink-0" />
            <p className="text-sm text-muted">
              Your phone, WhatsApp, and email stay private by default until you share them.
            </p>
          </div>
          {privacy ? <PrivacyForm initial={privacy} /> : null}
        </Card>
        <Card title="Signed-in devices">{sessions ? <Sessions items={sessions.items} /> : null}</Card>
        <Card title="Email notifications">{prefs ? <EmailPreferences initial={prefs.items} /> : null}</Card>
        <Card title="Blocked members">
          <Blocks items={blocks?.items ?? []} />
        </Card>
        <Card title="Account">
          <div className="grid gap-3">
            <ChangePassword />
            <CloseAccount />
          </div>
        </Card>
      </div>
    </>
  );
}
