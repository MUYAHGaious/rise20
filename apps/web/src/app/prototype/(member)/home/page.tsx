import type { Metadata } from "next";
import Link from "next/link";
import { Card, formatWhen } from "@/components/ui/layout";
import { JourneyProgress } from "@/components/journey/JourneyProgress";
import { ACTIVITY_TEXT, activity, board, dashboard } from "@/prototype/fixtures";
import { ROLE_LABEL, STATUS_LABEL } from "@/lib/board";
import { Icon3D, LEVEL_ICON, type Icon3DName } from "@/components/ui/Icon3D";
import {
  BellIcon,
  BoardIcon,
  ChatIcon,
  CheckIcon,
  ChevronRightIcon,
  CommunityIcon,
  InviteIcon,
  ShieldIcon,
  UserIcon,
} from "@/components/ui/icons";

export const metadata: Metadata = { title: "Home" };

const SHORTCUTS = [
  { href: "/prototype/board", label: "Board", icon: BoardIcon },
  { href: "/prototype/chat", label: "Chat", icon: ChatIcon },
  { href: "/prototype/community", label: "Community", icon: CommunityIcon },
  { href: "/prototype/invitations", label: "Invite", icon: InviteIcon },
  { href: "/prototype/profile", label: "Profile", icon: UserIcon },
];

const ACTIVITY_ICON: Record<string, Icon3DName> = {
  "review.confirmed": "medal",
  "chat.message": "handshake",
  announcement: "bell",
  "group.assigned": "star",
};

export default function HomePage() {
  const d = dashboard;
  const filled = board.seats.filter((s) => s.occupant).length;
  const firstName = d.display_name.split(" ")[0];
  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)] lg:gap-8">
      <div className="grid content-start gap-6">
        <header>
          <p className="text-muted">Welcome back</p>
          <h1 className="font-display text-[2rem] leading-tight font-semibold tracking-tight">{firstName}</h1>
        </header>

        {/* The one bold element on the screen: the member's card. */}
        <section aria-label="Your membership" className="gold-card relative overflow-hidden rounded-[1.75rem] p-5">
          <svg aria-hidden="true" focusable="false" viewBox="0 0 200 200" className="pointer-events-none absolute -top-10 -right-12 size-56 opacity-20">
            {[30, 55, 80, 105].map((r) => (
              <circle key={r} cx="100" cy="100" r={r} fill="none" stroke="#e7c16f" strokeWidth="1.5" />
            ))}
          </svg>
          <Icon3D name={LEVEL_ICON[d.level?.code ?? ""] ?? "star"} size={84} className="absolute top-4 right-4 drop-shadow-[0_10px_14px_rgb(0_0_0/0.45)]" />
          <div className="relative">
            <p className="text-sm font-semibold">RISE 20 member</p>
            <p className="mt-6 font-display text-2xl font-bold tracking-tight">{d.display_name}</p>
            <p className="text-sm font-medium opacity-80">{d.group?.name}</p>
            <dl className="mt-6 grid grid-cols-3 gap-2">
              <div>
                <dt className="text-xs font-medium opacity-75">Level</dt>
                <dd className="font-display text-base font-bold">{d.level?.display_name}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium opacity-75">Role</dt>
                <dd className="font-display text-base font-bold">{d.role ? ROLE_LABEL[d.role] : "None yet"}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium opacity-75">Status</dt>
                <dd className="flex items-center gap-1 font-display text-base font-bold">
                  {d.seat_status === "confirmed" ? <CheckIcon size={16} /> : null}
                  {d.seat_status ? STATUS_LABEL[d.seat_status] : "None yet"}
                </dd>
              </div>
            </dl>
          </div>
        </section>

        <nav aria-label="Shortcuts">
          <ul className="grid grid-cols-5 gap-1">
            {SHORTCUTS.map((q) => (
              <li key={q.href}>
                <Link href={q.href} className="group flex flex-col items-center gap-2 rounded-2xl py-1 text-xs font-medium text-muted hover:text-fg">
                  <span className="grid size-14 place-items-center rounded-full bg-surface text-accent ring-1 ring-navy/5 group-hover:bg-panel">
                    <q.icon size={22} />
                  </span>
                  {q.label}
                </Link>
              </li>
            ))}
          </ul>
        </nav>

        <Card title="Your journey">
          <JourneyProgress journey={d.journey} />
        </Card>
      </div>

      <div className="grid content-start gap-6">
        <Link href="/prototype/board" className="flex items-center gap-4 rounded-card bg-surface/80 p-5 ring-1 ring-navy/5 hover:bg-surface">
          <span className="grid size-12 shrink-0 place-items-center rounded-full bg-ink/70 text-accent">
            <BoardIcon size={22} />
          </span>
          <span className="min-w-0 flex-1">
            <span className="block font-display text-lg font-semibold tracking-tight">{d.group?.name}</span>
            <span className="block text-sm text-muted">{filled} of 15 positions filled</span>
            <span aria-hidden="true" className="mt-2 block h-1.5 overflow-hidden rounded-full bg-ink">
              <span className="block h-full rounded-full bg-gold" style={{ width: `${(filled / 15) * 100}%` }} />
            </span>
          </span>
          <ChevronRightIcon className="shrink-0 text-muted" />
        </Link>

        <Card title="Recent activity">
          <ul className="grid gap-4">
            {activity.map((a) => {
              const icon = ACTIVITY_ICON[a.event_type] ?? "bell";
              return (
                <li key={a.id} className="flex items-start gap-3">
                  <span className="grid size-11 shrink-0 place-items-center rounded-2xl bg-ink">
                    <Icon3D name={icon} size={28} />
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block leading-snug">{ACTIVITY_TEXT[a.event_type]?.(a.params) ?? a.event_type}</span>
                    <time dateTime={a.created_at} className="text-sm text-muted">
                      {formatWhen(a.created_at)}
                    </time>
                  </span>
                </li>
              );
            })}
          </ul>
        </Card>

        <Card title="Account">
          <ul className="grid gap-3">
            <li className="flex items-center gap-3">
              <ShieldIcon className="text-success" /> Email verified
            </li>
            <li className="flex items-center gap-3">
              <ShieldIcon className="text-success" /> Active on 2 devices
            </li>
            <li>
              <Link href="/prototype/notifications" className="flex min-h-11 items-center gap-3 text-accent underline-offset-4 hover:underline">
                <BellIcon /> {d.unread_notifications} unread notifications
              </Link>
            </li>
          </ul>
        </Card>
      </div>
    </div>
  );
}
