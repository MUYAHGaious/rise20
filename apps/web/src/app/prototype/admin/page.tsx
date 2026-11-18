import type { Metadata } from "next";
import Link from "next/link";
import { Logo } from "@/components/brand/Logo";
import { PrototypeBanner } from "@/components/ui/PrototypeBanner";
import { Card } from "@/components/ui/layout";
import { ShieldIcon } from "@/components/ui/icons";
import { adminOverview as o } from "@/prototype/fixtures";

export const metadata: Metadata = { title: "Admin" };

const SECTIONS = [
  "Overview",
  "Members",
  "Boards",
  "Seat proposals",
  "Moderation",
  "Announcements",
  "Invitations",
  "Audit log",
  "Configuration",
];

const QUEUES = [
  { label: "Open reports", value: o.open_reports, note: "Moderation queue" },
  { label: "Reviews waiting", value: o.pending_reviews, note: "Across all boards" },
  { label: "Seat proposals", value: o.pending_proposals, note: "Need a second administrator" },
  { label: "Closure requests", value: o.pending_closures, note: "Account closures" },
  { label: "Support requests", value: o.open_support_requests, note: "Open or in progress" },
];

const RECENT_AUDIT = [
  { seq: 5821, action: "member.suspend", actor: "Admin A.", target: "@spam_account_12", reason: "Repeated spam in chat", when: "18 Nov 10:42" },
  { seq: 5820, action: "proposal.approve", actor: "Admin B.", target: "GENESIS Board 7 · seat 12", reason: "Proposed by Admin A.", when: "18 Nov 09:15" },
  { seq: 5819, action: "review_type.create", actor: "Admin A.", target: "Orientation attended", reason: "New onboarding step", when: "17 Nov 16:03" },
];

function Stat({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div className="rounded-card border border-line bg-panel p-4">
      <p className="text-sm text-muted">{label}</p>
      <p className="mt-1 font-display text-3xl font-semibold tabular-nums">{value}</p>
      {sub ? <p className="text-sm text-muted">{sub}</p> : null}
    </div>
  );
}

const fmt = new Intl.NumberFormat("en-GB");

export default function AdminOverviewPage() {
  const fill = Math.round((o.groups.seats_filled / o.groups.seats_total) * 100);
  return (
    <>
      <PrototypeBanner />
      <div className="lg:flex">
        <nav aria-label="Administration" className="border-b border-line bg-surface lg:sticky lg:top-0 lg:h-dvh lg:w-60 lg:shrink-0 lg:border-r lg:border-b-0 lg:p-4">
          <div className="hidden px-2 pb-5 lg:block">
            <Logo size={34} />
            <p className="mt-1 pl-0.5 text-sm text-muted">Administration</p>
          </div>
          <ul className="flex gap-1 overflow-x-auto px-3 py-2 lg:grid lg:px-0 lg:py-0">
            {SECTIONS.map((s, i) => (
              <li key={s} className="shrink-0">
                <Link
                  href="/prototype/admin"
                  aria-current={i === 0 ? "page" : undefined}
                  className={`flex min-h-11 items-center rounded-xl px-3 text-sm font-medium ${i === 0 ? "bg-panel text-accent" : "text-muted hover:bg-panel/60 hover:text-fg"}`}
                >
                  {s}
                </Link>
              </li>
            ))}
          </ul>
        </nav>

        <main id="main" className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-6 lg:px-10">
          <header className="mb-6 flex flex-wrap items-end justify-between gap-3">
            <div>
              <h1 className="font-display text-3xl font-semibold sm:text-4xl">Overview</h1>
              <p className="text-muted">Platform health and the work waiting for the team.</p>
            </div>
            <p className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-sm ${o.audit_chain_intact ? "border-success text-success" : "border-declined text-declined-text"}`}>
              <ShieldIcon size={16} />
              Audit log {o.audit_chain_intact ? "intact" : "altered"}
            </p>
          </header>

          <h2 className="sr-only">Accounts and boards</h2>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Stat label="Registered" value={fmt.format(o.accounts.registered)} />
            <Stat label="Verified" value={fmt.format(o.accounts.verified)} />
            <Stat label="Active" value={fmt.format(o.accounts.active)} sub={`${o.accounts.suspended} suspended`} />
            <Stat label="Seats filled" value={`${fill}%`} sub={`${fmt.format(o.groups.seats_filled)} of ${fmt.format(o.groups.seats_total)} · ${o.groups.active_groups} boards`} />
          </div>

          <div className="mt-4 grid gap-4 lg:grid-cols-2">
            <Card title="Waiting for action">
              <ul className="divide-y divide-line">
                {QUEUES.map((q) => (
                  <li key={q.label} className="flex items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
                    <div>
                      <p className="font-medium">{q.label}</p>
                      <p className="text-sm text-muted">{q.note}</p>
                    </div>
                    <span className={`min-w-10 rounded-full px-3 py-1 text-center font-semibold tabular-nums ${q.value > 0 ? "bg-gold text-on-gold" : "bg-ink text-muted"}`}>
                      {q.value}
                    </span>
                  </li>
                ))}
              </ul>
            </Card>
            <Card title="System">
              <dl className="grid grid-cols-2 gap-3">
                <div>
                  <dt className="text-sm text-muted">Database</dt>
                  <dd className="font-semibold text-success">{o.database_ok ? "Healthy" : "Unavailable"}</dd>
                </div>
                <div>
                  <dt className="text-sm text-muted">Emails queued</dt>
                  <dd className="font-semibold tabular-nums">{o.email.queued}</dd>
                </div>
                <div>
                  <dt className="text-sm text-muted">Emails failed (24 h)</dt>
                  <dd className="font-semibold tabular-nums text-declined-text">{o.email.failed_last_24h}</dd>
                </div>
                <div>
                  <dt className="text-sm text-muted">Audit chain</dt>
                  <dd className="font-semibold text-success">Verified 06:00</dd>
                </div>
              </dl>
            </Card>
          </div>

          <Card title="Recent audit entries" className="mt-4">
            <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Recent audit entries table">
              <table className="w-full min-w-[40rem] text-left text-sm">
                <thead className="text-xs uppercase tracking-wider text-muted">
                  <tr>
                    <th scope="col" className="py-2 pr-3">#</th>
                    <th scope="col" className="py-2 pr-3">Action</th>
                    <th scope="col" className="py-2 pr-3">By</th>
                    <th scope="col" className="py-2 pr-3">Target</th>
                    <th scope="col" className="py-2 pr-3">Reason</th>
                    <th scope="col" className="py-2">When</th>
                  </tr>
                </thead>
                <tbody>
                  {RECENT_AUDIT.map((a) => (
                    <tr key={a.seq} className="border-t border-line">
                      <td className="py-2.5 pr-3 tabular-nums text-muted">{a.seq}</td>
                      <td className="py-2.5 pr-3 font-mono text-xs">{a.action}</td>
                      <td className="py-2.5 pr-3">{a.actor}</td>
                      <td className="py-2.5 pr-3">{a.target}</td>
                      <td className="py-2.5 pr-3 text-muted">{a.reason}</td>
                      <td className="py-2.5 whitespace-nowrap text-muted">{a.when}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </main>
      </div>
    </>
  );
}
