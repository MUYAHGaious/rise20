import type { Metadata } from "next";
import Link from "next/link";
import { getTranslations } from "next-intl/server";
import { Emblem, LEVEL_EMBLEM, type EmblemName } from "@/components/brand/Emblem";
import { JourneyProgress } from "@/components/journey/JourneyProgress";
import { Card, formatWhen } from "@/components/ui/layout";
import { BellIcon, BoardIcon, ChatIcon, ChevronRightIcon, CheckIcon, CommunityIcon, InviteIcon, ShieldIcon, UserIcon } from "@/components/ui/icons";
import { requireMember } from "@/lib/api/server";

export const metadata: Metadata = { title: "Home" };

const SHORTCUTS = [
  { href: "/board", label: "scBoard", icon: BoardIcon },
  { href: "/chat", label: "scChat", icon: ChatIcon },
  { href: "/community", label: "scCommunity", icon: CommunityIcon },
  { href: "/invitations", label: "scInvite", icon: InviteIcon },
  { href: "/profile", label: "scProfile", icon: UserIcon },
] as const;

const NOTE_EMBLEM: Record<string, EmblemName> = {
  "review.confirmed": "confirmed",
  "review.declined": "bell",
  "group.assigned": "star",
  "level.updated": "ascend",
  announcement: "bell",
  "security.new_sign_in": "bell",
  "invitation.used": "star",
};

export default async function HomePage() {
  const t = await getTranslations("home");
  const tr = await getTranslations("roles");
  const ts = await getTranslations("status");
  const { api, me } = await requireMember();
  const [{ data: d }, { data: notes }, { data: sessions }] = await Promise.all([
    api.GET("/api/v1/dashboard/summary"),
    api.GET("/api/v1/notifications", { params: { query: { limit: 5 } } }),
    api.GET("/api/v1/auth/sessions"),
  ]);
  if (!d) throw new Error("Dashboard unavailable");
  const firstName = d.display_name.split(" ")[0];

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)] lg:gap-8">
      <div className="grid content-start gap-6">
        <header>
          <p className="text-muted">{t("welcomeBack")}</p>
          <h1 className="font-display text-[2rem] leading-tight font-semibold tracking-tight">{firstName}</h1>
        </header>

        <section aria-label={t("membership")} className="gold-card relative overflow-hidden rounded-[1.75rem] p-5">
          <svg aria-hidden="true" focusable="false" viewBox="0 0 200 200" className="pointer-events-none absolute -top-10 -right-12 size-56 opacity-20">
            {[30, 55, 80, 105].map((r) => (
              <circle key={r} cx="100" cy="100" r={r} fill="none" stroke="#e7c16f" strokeWidth="1.5" />
            ))}
          </svg>
          <Emblem name={LEVEL_EMBLEM[d.level?.code ?? ""] ?? "star"} size={88} className="absolute top-4 right-4 drop-shadow-[0_10px_14px_rgb(0_0_0/0.45)]" />
          <div className="relative">
            <p className="text-sm font-semibold">{t("member")}</p>
            <p className="mt-6 font-display text-2xl font-bold tracking-tight">{d.display_name}</p>
            <p className="text-sm font-medium opacity-80">{d.group?.name ?? "Not on a board yet"}</p>
            <dl className="mt-6 grid grid-cols-3 gap-2">
              <div>
                <dt className="text-xs font-medium opacity-75">{t("level")}</dt>
                <dd className="font-display text-base font-bold">{d.level?.display_name ?? t("noneYet")}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium opacity-75">{t("role")}</dt>
                <dd className="font-display text-base font-bold">{d.role ? tr(d.role) : t("noneYet")}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium opacity-75">{t("status")}</dt>
                <dd className="flex items-center gap-1 font-display text-base font-bold">
                  {d.seat_status === "confirmed" ? <CheckIcon size={16} /> : null}
                  {d.seat_status ? ts(d.seat_status) : t("noneYet")}
                </dd>
              </div>
            </dl>
          </div>
        </section>

        <nav aria-label={t("shortcuts")}>
          <ul className="grid grid-cols-5 gap-1">
            {SHORTCUTS.map((q) => (
              <li key={q.href}>
                <Link href={q.href} className="group flex flex-col items-center gap-2 rounded-2xl py-1 text-xs font-medium text-muted hover:text-fg">
                  <span className="grid size-14 place-items-center rounded-full bg-surface text-accent ring-1 ring-navy/5 group-hover:bg-panel">
                    <q.icon size={22} />
                  </span>
                  {t(q.label)}
                </Link>
              </li>
            ))}
          </ul>
        </nav>

        <Card title={t("journey")}>
          <JourneyProgress journey={d.journey} />
        </Card>
      </div>

      <div className="grid content-start gap-6">
        {d.group ? (
          <Link href="/board" className="flex items-center gap-4 rounded-card bg-surface p-5 shadow-[0_10px_30px_-20px_rgb(16_27_48/0.35)] ring-1 ring-navy/5 hover:bg-ink">
            <span className="grid size-12 shrink-0 place-items-center rounded-full bg-ink/70 text-accent">
              <BoardIcon size={22} />
            </span>
            <span className="min-w-0 flex-1">
              <span className="block font-display text-lg font-semibold tracking-tight">{d.group.name}</span>
              <span className="block text-sm text-muted">{d.unread_chat > 0 ? `${d.unread_chat} new chat messages` : "Open your board"}</span>
            </span>
            <ChevronRightIcon className="shrink-0 text-muted" />
          </Link>
        ) : (
          <Card title="Your board">
            <p className="text-muted">The RISE 20 team places members on boards. You’ll get a notification as soon as you have a position.</p>
          </Card>
        )}

        <Card title={t("activity")}>
          {notes && notes.items.length > 0 ? (
            <ul className="grid gap-4">
              {notes.items.map((n) => (
                <li key={n.id} className="flex items-start gap-3">
                  <Emblem name={NOTE_EMBLEM[n.event_type] ?? "bell"} size={44} dim={n.read} />
                  <span className="min-w-0 flex-1">
                    <span className="block font-medium leading-snug">{n.title}</span>
                    <span className="block text-sm text-muted">{n.body}</span>
                    <time dateTime={n.created_at} className="text-sm text-muted">
                      {formatWhen(n.created_at)}
                    </time>
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-muted">Nothing yet. Updates about your board and account will appear here.</p>
          )}
        </Card>

        <Card title={t("account")}>
          <ul className="grid gap-3">
            <li className="flex items-center gap-3">
              <ShieldIcon className="text-success" /> {me.email_verified ? t("emailVerified") : "Email not confirmed"}
            </li>
            <li className="flex items-center gap-3">
              <ShieldIcon className="text-success" /> {t("devices", { count: sessions?.items.length ?? 1 })}
            </li>
            <li>
              <Link href="/notifications" className="flex min-h-11 items-center gap-3 text-accent underline-offset-4 hover:underline">
                <BellIcon /> {t("unreadNotifications", { count: d.unread_notifications })}
              </Link>
            </li>
          </ul>
        </Card>
      </div>
    </div>
  );
}
