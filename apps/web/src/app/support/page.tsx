import type { Metadata } from "next";
import Link from "next/link";
import { getTranslations } from "next-intl/server";
import { Logo } from "@/components/brand/Logo";
import { AppShell } from "@/components/nav/AppShell";
import { SupportForm } from "@/components/support/SupportForm";
import { LocaleSwitch } from "@/components/ui/LocaleSwitch";
import { LottiePlayer } from "@/components/ui/LottiePlayer";
import { ThemeToggle } from "@/components/ui/ThemeToggle";
import { Card, PageHeader, formatWhen } from "@/components/ui/layout";
import { isStaff, serverApi } from "@/lib/api/server";

export const metadata: Metadata = { title: "Support" };

const HELP = [
  {
    q: "Why can’t I sign in to my account?",
    a: "Your email may still need confirmation, or your account may be suspended (for example after missing a 24-hour board timer). Send a message here with the email on your account and the RISE 20 team will review it.",
  },
  {
    q: "Who can see my phone number?",
    a: "Nobody, unless you choose to share it in Profile → Privacy. You can stop sharing at any time.",
  },
  {
    q: "How do I invite someone?",
    a: "Open Invitations, tap Create link, then Copy. Each link works once and expires 6 hours after you create it.",
  },
  {
    q: "Why can’t I create a second account?",
    a: "RISE 20 allows one account per device and per phone number. If you share a phone with family, send us a message here so our team can help.",
  },
  {
    q: "How do I report a message?",
    a: "Use the flag button next to the message in Board Chat. A moderator reviews every report.",
  },
  {
    q: "How do levels change?",
    a: "Levels advance automatically as you complete your board requirements (for example receiving confirmed gifts as a Legend). Every change appears in My Journey.",
  },
];

const STATUS: Record<string, string> = { open: "Open", in_progress: "In progress", resolved: "Resolved" };

export default async function SupportPage() {
  const api = await serverApi();
  const { data: me } = await api.GET("/api/v1/me");

  if (me) {
    const [{ data: summary }, { data }] = await Promise.all([
      api.GET("/api/v1/dashboard/summary"),
      api.GET("/api/v1/support/requests"),
    ]);
    return (
      <AppShell
        base=""
        badges={{ chat: summary?.unread_chat ?? 0, notifications: summary?.unread_notifications ?? 0 }}
        member={{ name: me.display_name, initials: me.initials, avatarUrl: me.avatar_url }}
        staff={isStaff(me.role)}
      >
        <PageHeader
          title="Support"
          intro="Answers to common questions, or send us a message."
          action={<LottiePlayer name="security-shield" loop className="size-14 shrink-0 sm:size-20" />}
        />
        <div className="grid gap-4 lg:grid-cols-2">
          <Card title="Help centre">
            <div className="grid gap-2">
              {HELP.map((h) => (
                <details key={h.q} className="border-b border-line py-1.5">
                  <summary className="flex min-h-11 cursor-pointer items-center py-2 font-medium">{h.q}</summary>
                  <p className="pb-2 text-muted">{h.a}</p>
                </details>
              ))}
            </div>
          </Card>
          <Card title="Contact support">
            <SupportForm />
          </Card>
          {data && data.items.length > 0 ? (
            <Card title="Your requests" className="lg:col-span-2">
              <ul className="grid gap-2">
                {data.items.map((r) => (
                  <li key={r.id} className="border-b border-line py-3">
                    <p className="font-medium">
                      {r.subject} <span className="text-sm text-muted">· {STATUS[r.status] ?? r.status}</span>
                    </p>
                    <p className="text-sm text-muted">Sent {formatWhen(r.created_at)}</p>
                    {r.resolution_note ? <p className="mt-1">{r.resolution_note}</p> : null}
                  </li>
                ))}
              </ul>
            </Card>
          ) : null}
        </div>
      </AppShell>
    );
  }

  const tc = await getTranslations("common");
  return (
    <div className="min-h-dvh">
      <header className="mx-auto flex w-full max-w-5xl items-center justify-between gap-2 px-4 py-4 sm:gap-3 sm:px-8 sm:py-5">
        <Link href="/" className="w-fit shrink-0">
          <Logo size={32} />
        </Link>
        <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
          <LocaleSwitch />
          <ThemeToggle labels={{ toDark: tc("themeToDark"), toLight: tc("themeToLight") }} />
          <Link href="/sign-in" className="inline-flex min-h-11 items-center whitespace-nowrap rounded-full px-3.5 text-sm font-semibold text-fg hover:bg-ink sm:px-4">
            Sign in
          </Link>
        </div>
      </header>
      <main id="main" className="mx-auto w-full max-w-5xl px-5 pt-4 pb-16 sm:px-8">
        <PageHeader
          title="Support"
          intro="Having trouble signing in, signing up, or using your account? Send us a message and we’ll reply by email."
          action={<LottiePlayer name="security-shield" loop className="size-14 shrink-0 sm:size-20" />}
        />
        <div className="grid gap-4 lg:grid-cols-2">
          <Card title="Contact support">
            <SupportForm visitor />
          </Card>
          <Card title="Help centre">
            <div className="grid gap-2">
              {HELP.map((h) => (
                <details key={h.q} className="border-b border-line py-1.5">
                  <summary className="flex min-h-11 cursor-pointer items-center py-2 font-medium">{h.q}</summary>
                  <p className="pb-2 text-muted">{h.a}</p>
                </details>
              ))}
            </div>
          </Card>
        </div>
      </main>
    </div>
  );
}
