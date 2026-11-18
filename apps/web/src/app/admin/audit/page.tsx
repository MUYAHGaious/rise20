import type { Metadata } from "next";
import Link from "next/link";
import { VerifyAudit } from "@/components/admin/VerifyAudit";
import { AdminHeader, Empty, Panel, Table, when } from "@/components/admin/ui";
import { inputClass } from "@/components/ui/layout";
import { requireAdmin } from "@/lib/api/server";

export const metadata: Metadata = { title: "Audit log" };

function str(v: string | string[] | undefined): string | undefined {
  return typeof v === "string" && v.trim() ? v.trim() : undefined;
}

export default async function AuditPage(props: PageProps<"/admin/audit">) {
  const { api } = await requireAdmin();
  const params = await props.searchParams;
  const action = str(params.action);
  const target_type = str(params.target_type);
  const since = str(params.since);
  const cursor = str(params.cursor);
  const { data } = await api.GET("/api/v1/admin/audit-logs", {
    params: { query: { action, target_type, since: since ? new Date(since).toISOString() : undefined, cursor, limit: 50 } },
  });
  const items = data?.items ?? [];
  const keep = { ...(action ? { action } : {}), ...(target_type ? { target_type } : {}), ...(since ? { since } : {}) };
  return (
    <>
      <AdminHeader
        title="Audit log"
        intro="Every sensitive or administrative action, with who did it and why. Entries can’t be edited or deleted, and each one is linked to the one before it so tampering shows up."
        action={<VerifyAudit />}
      />
      <Panel>
        <form className="mb-4 flex flex-wrap items-end gap-3" action="/admin/audit">
          <div className="min-w-48 flex-1">
            <label htmlFor="f-action" className="mb-1 block text-sm font-medium">
              Action
            </label>
            <input id="f-action" name="action" defaultValue={action} placeholder="for example member.suspended" className={inputClass} />
          </div>
          <div className="min-w-40">
            <label htmlFor="f-target" className="mb-1 block text-sm font-medium">
              Target type
            </label>
            <input id="f-target" name="target_type" defaultValue={target_type} placeholder="user, group…" className={inputClass} />
          </div>
          <div>
            <label htmlFor="f-since" className="mb-1 block text-sm font-medium">
              Since
            </label>
            <input id="f-since" name="since" type="date" defaultValue={since} className={inputClass} />
          </div>
          <button type="submit" className="inline-flex min-h-12 items-center rounded-full bg-navy px-6 text-sm font-semibold text-white">
            Filter
          </button>
        </form>
        {items.length > 0 ? (
          <Table label="Audit entries" head={["#", "Action", "By", "Approved by", "Target", "Reason", "When"]}>
            {items.map((a) => (
              <tr key={a.seq}>
                <td className="tabular-nums text-muted">{a.seq}</td>
                <td className="font-mono text-xs">{a.action}</td>
                <td>{a.actor?.display_name ?? "System"}</td>
                <td className="text-muted">{a.approver?.display_name ?? "—"}</td>
                <td className="text-muted">
                  {a.target_type === "user" && a.target_id ? (
                    <Link href={`/admin/members/${a.target_id}`} className="text-accent underline-offset-4 hover:underline">
                      member
                    </Link>
                  ) : (
                    a.target_type
                  )}
                </td>
                <td className="max-w-72 text-muted">{a.reason ?? "—"}</td>
                <td className="whitespace-nowrap text-muted">{when(a.created_at)}</td>
              </tr>
            ))}
          </Table>
        ) : (
          <Empty>No entries match.</Empty>
        )}
        {data?.next_cursor ? (
          <Link
            href={`/admin/audit?${new URLSearchParams({ ...keep, cursor: data.next_cursor }).toString()}`}
            className="mt-3 inline-flex min-h-11 items-center text-sm font-semibold text-accent underline-offset-4 hover:underline"
          >
            Older entries
          </Link>
        ) : null}
      </Panel>
    </>
  );
}
