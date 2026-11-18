import type { Metadata } from "next";
import Link from "next/link";
import { ActionForm } from "@/components/admin/ActionForm";
import { AdminHeader, Empty, Panel, Pill, Table, when } from "@/components/admin/ui";
import { requireAdmin } from "@/lib/api/server";

export const metadata: Metadata = { title: "Invitations" };

const TONE = { active: "gold", used: "good", expired: "neutral", revoked: "bad" } as const;

export default async function AdminInvitationsPage(props: PageProps<"/admin/invitations">) {
  const { api } = await requireAdmin();
  const params = await props.searchParams;
  const cursor = typeof params.cursor === "string" ? params.cursor : undefined;
  const [{ data: summary }, { data }] = await Promise.all([
    api.GET("/api/v1/admin/invitations/summary"),
    api.GET("/api/v1/admin/invitations", { params: { query: { cursor, limit: 25 } } }),
  ]);
  const items = data?.items ?? [];
  const stats = summary
    ? [
        ["Created", summary.created_last_7_days],
        ["Used", summary.used_last_7_days],
        ["Expired", summary.expired_last_7_days],
        ["Revoked", summary.revoked_last_7_days],
        ["Blocked by rate limit", summary.rate_limited_last_7_days],
      ]
    : [];
  return (
    <>
      <AdminHeader title="Invitations" intro="Links members created in the last week. Each works once and expires 6 hours after creation. Revoke a link that was shared somewhere it shouldn’t be." />
      <Panel title="Last 7 days">
        <dl className="grid grid-cols-2 gap-3 sm:grid-cols-5">
          {stats.map(([label, value]) => (
            <div key={label} className="rounded-xl bg-ink px-4 py-3">
              <dt className="text-sm text-muted">{label}</dt>
              <dd className="font-display text-2xl font-semibold tabular-nums">{value}</dd>
            </div>
          ))}
        </dl>
      </Panel>
      <Panel title="Links" className="mt-4">
        {items.length > 0 ? (
          <Table label="Invitation links" head={["Created by", "Status", "Created", "Expires", ""]}>
            {items.map((l) => (
              <tr key={l.id}>
                <td>{l.inviter.display_name}</td>
                <td>
                  <Pill tone={TONE[l.status]}>{l.status}</Pill>
                </td>
                <td className="whitespace-nowrap text-muted">{when(l.created_at)}</td>
                <td className="whitespace-nowrap text-muted">{when(l.expires_at)}</td>
                <td className="min-w-64">
                  {l.status === "active" ? (
                    <ActionForm compact path={`/api/v1/admin/invitations/${l.id}/revoke`} fields={[{ name: "reason", label: "Reason", type: "text", required: true }]} submitLabel="Revoke" tone="danger" done="Revoked." />
                  ) : null}
                </td>
              </tr>
            ))}
          </Table>
        ) : (
          <Empty>No invitation links yet.</Empty>
        )}
        {data?.next_cursor ? (
          <Link href={`/admin/invitations?cursor=${encodeURIComponent(data.next_cursor)}`} className="mt-3 inline-flex min-h-11 items-center text-sm font-semibold text-accent underline-offset-4 hover:underline">
            Older links
          </Link>
        ) : null}
      </Panel>
    </>
  );
}
