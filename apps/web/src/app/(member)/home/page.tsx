import type { Metadata } from "next";
import Link from "next/link";
import { getTranslations } from "next-intl/server";
import { Emblem, LEVEL_EMBLEM, type EmblemName } from "@/components/brand/Emblem";
import { InteractiveJourney } from "@/components/journey/InteractiveJourney";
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
  "gift.pending": "star",
  "gift.confirmed": "confirmed",
  "board.completed": "summit",
  "board.split": "ascend",
  "board.upgrade_offer": "star",
  "board.auto_joined": "ascend",
  "account.system_owned": "bell",
};

export default async function HomePage() {
  const t = await getTranslations("home");
  const tr = await getTranslations("roles");
  const ts = await getTranslations("status");
  const { api, me } = await requireMember();
  const [{ data: d }, { data: notes }, { data: sessions }, { data: myBoards }, { data: pendingUpgrade }] = await Promise.all([
    api.GET("/api/v1/dashboard/summary"),
    api.GET("/api/v1/notifications", { params: { query: { limit: 5 } } }),
    api.GET("/api/v1/auth/sessions"),
    api.GET("/api/v1/groups/mine"),
    api.GET("/api/v1/board-upgrades/pending"),
  ]);
  if (!d) throw new Error("Dashboard unavailable");
  const boardList = myBoards?.items ?? [];
  const pendingOffer = pendingUpgrade?.offer ?? null;
  const firstName = d.display_name.split(" ")[0];

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)] lg:gap-8">
      <div className="grid content-start gap-6">
        <header>
          <p className="text-muted">{t("welcomeBack")}</p>
          <h1 className="font-display text-[2rem] leading-tight font-semibold tracking-tight">{firstName}</h1>
        </header>

        <section aria-label={t("membership")} className="flex items-start gap-4 border-y border-line py-5">
          <Emblem name={LEVEL_EMBLEM[d.level?.code ?? ""] ?? "star"} size={64} className="shrink-0" />
          <div className="min-w-0 flex-1">
            <p className="font-display text-xl font-bold tracking-tight">{d.display_name}</p>
            <p className="text-sm text-muted">{d.group?.name ?? "Not on a board yet"}</p>
            <dl className="mt-4 grid grid-cols-3 gap-2">
              <div>
                <dt className="text-xs text-muted">{t("level")}</dt>
                <dd className="font-semibold">{d.level?.display_name ?? t("noneYet")}</dd>
              </div>
              <div>
                <dt className="text-xs text-muted">{t("role")}</dt>
                <dd className="font-semibold">{d.role ? tr(d.role) : t("noneYet")}</dd>
              </div>
              <div>
                <dt className="text-xs text-muted">{t("status")}</dt>
                <dd className="flex items-center gap-1 font-semibold">
                  {d.seat_status === "confirmed" ? <CheckIcon size={16} className="text-success" /> : null}
                  {d.seat_status ? ts(d.seat_status) : t("noneYet")}
                </dd>
              </div>
            </dl>
            {me.upline ? (
              <p className="mt-3 text-sm text-muted">
                Invited by <span className="font-medium text-fg">{me.upline.display_name}</span>
              </p>
            ) : null}
          </div>
        </section>

        {d.group && me.downline_confirmed < 2 ? (
          <Link
            href="/invitations"
            className="flex items-center gap-3 rounded-2xl border border-line bg-panel px-4 py-3 hover:ring-1 hover:ring-line-strong"
          >
            <InviteIcon size={22} className="shrink-0 text-accent" />
            <span className="min-w-0 flex-1 text-sm leading-snug">
              <span className="block font-semibold">
                Invite {2 - me.downline_confirmed} more{" "}
                {me.downline_confirmed === 1 ? "person" : "people"} to move up
              </span>
              <span className="block text-muted">
                {me.downline_confirmed === 1
                  ? "1 of your 2 invites has a confirmed seat. You need 2 before your next board."
                  : "You need 2 invited members with confirmed seats before your next board."}
              </span>
            </span>
            <ChevronRightIcon className="shrink-0 text-muted" />
          </Link>
        ) : null}
        {d.group && me.downline_confirmed >= 2 ? (
          <p className="flex items-center gap-2 rounded-2xl border border-line bg-panel px-4 py-3 text-sm">
            <CheckIcon size={18} className="shrink-0 text-success" />
            <span>
              Your 2 invites are confirmed — you’re on your way to the next board.
            </span>
          </p>
        ) : null}

        <nav aria-label={t("shortcuts")}>
          <ul className="grid grid-cols-5 gap-1">
            {SHORTCUTS.map((q) => (
              <li key={q.href}>
                <Link href={q.href} className="group flex flex-col items-center gap-2 rounded-2xl py-1 text-xs font-medium text-muted hover:text-fg">
                  <span className="grid size-12 place-items-center rounded-full text-accent ring-1 ring-line group-hover:ring-line-strong">
                    <q.icon size={22} />
                  </span>
                  {t(q.label)}
                </Link>
              </li>
            ))}
          </ul>
        </nav>

        <Card title={t("journey")}>
          <InteractiveJourney journey={d.journey} boards={boardList} pendingOffer={pendingOffer} />
        </Card>
      </div>

      <div className="grid content-start gap-6">
        {boardList.length > 1 || pendingOffer ? (
          <section aria-label="Your active boards" className="grid gap-2 border-t border-line pt-5">
            <h2 className="font-display text-lg font-semibold tracking-tight">Your boards</h2>
            {boardList.map((b) => (
              <Link
                key={b.group.id}
                data-level={b.group.level.code}
                href={`/board?group=${b.group.id}`}
                className="board-level-surface flex items-center gap-4 rounded-2xl border px-4 py-3 hover:ring-1 hover:ring-line-strong"
              >
                <BoardIcon size={24} className="shrink-0 text-accent" />
                <span className="min-w-0 flex-1">
                  <span className="flex items-center gap-2">
                    <span className="truncate font-semibold">{b.group.name}</span>
                    <span className="board-level-pill rounded-full border px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide">
                      {b.group.level.display_name}
                    </span>
                  </span>
                  <span className="block text-sm text-muted">
                    {tr(b.role)} · {ts(b.status)}
                  </span>
                </span>
                <ChevronRightIcon className="shrink-0 text-muted" />
              </Link>
            ))}
            {pendingOffer ? (
              <div
                data-level={pendingOffer.target_board.level.code}
                className="board-level-surface flex items-center gap-4 rounded-2xl border-2 border-dashed px-4 py-3"
              >
                <Emblem name={LEVEL_EMBLEM[pendingOffer.target_board.level.code] ?? "star"} size={36} className="shrink-0" />
                <span className="min-w-0 flex-1">
                  <span className="block font-semibold">
                    {pendingOffer.target_board.level.display_name} board unlocked!
                  </span>
                  <span className="block text-sm text-muted">
                    Click {pendingOffer.target_board.level.display_name} in your journey above to join{" "}
                    {pendingOffer.target_board.name}.
                  </span>
                </span>
              </div>
            ) : null}
          </section>
        ) : d.group ? (
          <Link
            data-level={d.level?.code}
            href="/board"
            className="board-level-surface flex items-center gap-4 rounded-2xl border px-4 py-3 hover:ring-1 hover:ring-line-strong"
          >
            <BoardIcon size={26} className="shrink-0 text-accent" />
            <span className="min-w-0 flex-1">
              <span className="flex items-center gap-2">
                <span className="font-display text-lg font-semibold tracking-tight">{d.group.name}</span>
                {d.level ? (
                  <span className="board-level-pill rounded-full border px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide">
                    {d.level.display_name}
                  </span>
                ) : null}
              </span>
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
