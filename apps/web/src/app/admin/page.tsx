import type { Metadata } from "next";
import Link from "next/link";
import { AdminHeader, Panel, Pill, Table, when } from "@/components/admin/ui";
import { ShieldIcon } from "@/components/ui/icons";
import { isAdmin, requireStaff } from "@/lib/api/server";

export const metadata: Metadata = { title: "Admin" };

const fmt = new Intl.NumberFormat("en-GB");

function Stat({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div className="rounded-[1.5rem] bg-surface p-4 shadow-[0_10px_30px_-20px_rgb(16_27_48/0.35)] ring-1 ring-navy/5">
      <p className="text-sm text-muted">{label}</p>
      <p className="mt-1 font-display text-3xl font-semibold tabular-nums">{value}</p>
      {sub ? <p className="text-sm text-muted">{sub}</p> : null}
    </div>
  );
}

export default async function AdminOverviewPage() {
  const { api, me } = await requireStaff();
  const admin = isAdmin(me.role);
  const [{ data: o }, audit] = await Promise.all([
    api.GET("/api/v1/admin/overview"),
    admin ? api.GET("/api/v1/admin/audit-logs", { params: { query: { limit: 8 } } }) : Promise.resolve({ data: undefined }),
  ]);
  if (!o) throw new Error("Overview unavailable");
  const fill = o.groups.seats_total ? Math.round((o.groups.seats_filled / o.groups.seats_total) * 100) : 0;
  const queues = [
    { label: "Open reports", value: o.open_reports, note: "Moderation queue", href: "/admin/moderation" },
    { label: "Open support requests", value: o.open_support_requests, note: "Open or in progress", href: "/admin/support" },
    { label: "Reviews waiting", value: o.pending_reviews, note: "Across all boards", href: null },
    ...(admin
      ? [
          { label: "Seat proposals", value: o.pending_proposals, note: "Need a second administrator", href: "/admin/proposals" },
          { label: "Closure requests", value: o.pending_closures, note: "Account closures", href: "/admin/closures" },
        ]
      : []),
  ];
  return (
    <>
      <AdminHeader
        title="Overview"
        intro="Platform health and the work waiting for the team."
        action={
          <Pill tone={o.audit_chain_intact ? "good" : "bad"}>
            <span className="inline-flex items-center gap-1.5">
              <ShieldIcon size={14} /> Audit log {o.audit_chain_intact ? "intact" : "altered"}
            </span>
          </Pill>
        }
      />
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Registered" value={fmt.format(o.accounts.registered)} />
        <Stat label="Verified" value={fmt.format(o.accounts.verified)} />
        <Stat label="Active" value={fmt.format(o.accounts.active)} sub={`${o.accounts.suspended} suspended`} />
        <Stat label="Seats filled" value={`${fill}%`} sub={`${o.groups.seats_filled} of ${o.groups.seats_total} · ${o.groups.active_groups} boards`} />
      </div>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Panel title="Waiting for action">
          <ul className="divide-y divide-line">
            {queues.map((q) => (
              <li key={q.label} className="flex items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
                <div>
                  {q.href ? (
                    <Link href={q.href} className="font-medium underline-offset-4 hover:underline">
                      {q.label}
                    </Link>
                  ) : (
                    <p className="font-medium">{q.label}</p>
                  )}
                  <p className="text-sm text-muted">{q.note}</p>
                </div>
                <span className={`min-w-10 rounded-full px-3 py-1 text-center font-semibold tabular-nums ${q.value > 0 ? "bg-gold text-on-gold" : "bg-ink text-muted"}`}>{q.value}</span>
              </li>
            ))}
          </ul>
        </Panel>
        <Panel title="System">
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
              <dd className={`font-semibold tabular-nums ${o.email.failed_last_24h > 0 ? "text-declined-text" : ""}`}>{o.email.failed_last_24h}</dd>
            </div>
            <div>
              <dt className="text-sm text-muted">Audit chain</dt>
              <dd className={`font-semibold ${o.audit_chain_intact ? "text-success" : "text-declined-text"}`}>{o.audit_chain_intact ? "Verified just now" : "Altered: investigate"}</dd>
            </div>
          </dl>
        </Panel>
      </div>
      {audit.data ? (
        <Panel title="Recent audit entries" className="mt-4">
          <Table label="Recent audit entries" head={["#", "Action", "By", "Target", "Reason", "When"]}>
            {audit.data.items.map((a) => (
              <tr key={a.seq}>
                <td className="tabular-nums text-muted">{a.seq}</td>
                <td className="font-mono text-xs">{a.action}</td>
                <td>{a.actor?.display_name ?? "System"}</td>
                <td className="text-muted">{a.target_type}</td>
                <td className="text-muted">{a.reason ?? "—"}</td>
                <td className="whitespace-nowrap text-muted">{when(a.created_at)}</td>
              </tr>
            ))}
          </Table>
          <Link href="/admin/audit" className="mt-3 inline-flex min-h-11 items-center text-sm font-semibold text-accent underline-offset-4 hover:underline">
            Open the full audit log
          </Link>
        </Panel>
      ) : null}
    </>
  );
}
