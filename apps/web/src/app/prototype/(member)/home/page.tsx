import type { Metadata } from "next";
import Link from "next/link";
import { Card, formatWhen } from "@/components/ui/layout";
import { JourneyProgress } from "@/components/journey/JourneyProgress";
import { ACTIVITY_TEXT, activity, board, dashboard } from "@/prototype/fixtures";
import { ROLE_LABEL, STATUS_LABEL } from "@/lib/board";
import { BoardIcon, ChatIcon, CommunityIcon, InviteIcon, ShieldIcon, UserIcon } from "@/components/ui/icons";

export const metadata: Metadata = { title: "Home" };

const QUICK_LINKS = [
  { href: "/prototype/board", label: "My Board", icon: BoardIcon },
  { href: "/prototype/community", label: "Community", icon: CommunityIcon },
  { href: "/prototype/invitations", label: "Invitations", icon: InviteIcon },
  { href: "/prototype/chat", label: "Board Chat", icon: ChatIcon },
  { href: "/prototype/profile", label: "Profile", icon: UserIcon },
];

export default function HomePage() {
  const d = dashboard;
  const filled = board.seats.filter((s) => s.occupant).length;
  const firstName = d.display_name.split(" ")[0];
  return (
    <>
      <header className="mb-6">
        <p className="text-sm text-muted">Welcome back,</p>
        <h1 className="font-display text-3xl font-semibold sm:text-4xl">{firstName}</h1>
      </header>

      <div className="grid gap-4 md:grid-cols-2">
        <Card title="Your journey" className="md:col-span-2">
          <JourneyProgress journey={d.journey} />
          <p className="mt-4 text-sm text-muted">
            Current level: <span className="font-semibold text-gold">{d.level?.display_name}</span>
          </p>
        </Card>

        <Card title="Your place">
          <dl className="grid grid-cols-2 gap-3">
            <div>
              <dt className="text-sm text-muted">Role</dt>
              <dd className="text-lg font-semibold">{d.role ? ROLE_LABEL[d.role] : "Not assigned"}</dd>
            </div>
            <div>
              <dt className="text-sm text-muted">Status</dt>
              <dd className="text-lg font-semibold">{d.seat_status ? STATUS_LABEL[d.seat_status] : "—"}</dd>
            </div>
            <div className="col-span-2">
              <dt className="text-sm text-muted">Board</dt>
              <dd>
                {d.group?.name} <span className="text-muted">· {filled} of 15 positions filled</span>
              </dd>
            </div>
          </dl>
          <Link href="/prototype/board" className="mt-4 inline-flex min-h-11 items-center font-semibold text-gold underline-offset-4 hover:underline">
            View my board
          </Link>
        </Card>

        <Card title="Account">
          <ul className="grid gap-3">
            <li className="flex items-center gap-3">
              <ShieldIcon className="text-success" />
              <span>Email verified</span>
            </li>
            <li className="flex items-center gap-3">
              <ShieldIcon className="text-success" />
              <span>Account active · 2 signed-in devices</span>
            </li>
            <li className="flex items-center gap-3 text-muted">
              <span className="grid size-5 place-items-center rounded-full bg-gold text-[11px] font-bold text-ink">{d.unread_notifications}</span>
              <Link href="/prototype/notifications" className="underline-offset-4 hover:text-white hover:underline">
                unread notifications
              </Link>
            </li>
          </ul>
        </Card>

        <Card title="Recent activity" className="md:col-span-2">
          <ul className="divide-y divide-line">
            {activity.map((a) => (
              <li key={a.id} className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 py-3 first:pt-0 last:pb-0">
                <span>{ACTIVITY_TEXT[a.event_type]?.(a.params) ?? a.event_type}</span>
                <time dateTime={a.created_at} className="text-sm text-muted">
                  {formatWhen(a.created_at)}
                </time>
              </li>
            ))}
          </ul>
        </Card>

        <nav aria-label="Shortcuts" className="md:col-span-2">
          <ul className="grid grid-cols-2 gap-3 sm:grid-cols-5">
            {QUICK_LINKS.map((q) => (
              <li key={q.href}>
                <Link href={q.href} className="flex min-h-20 flex-col items-center justify-center gap-2 rounded-card border border-line bg-panel/60 text-sm font-medium hover:border-gold/60 hover:text-gold">
                  <q.icon size={22} />
                  {q.label}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
      </div>
    </>
  );
}
