import type { Metadata } from "next";
import Link from "next/link";
import { AdminHeader, Empty, Panel, Pill, Table, when } from "@/components/admin/ui";
import { inputClass } from "@/components/ui/layout";
import { requireStaff } from "@/lib/api/server";

export const metadata: Metadata = { title: "Members" };

const STATUS_TONE = { active: "good", suspended: "bad", pending_verification: "warn", closed: "neutral" } as const;

export default async function MembersPage(props: PageProps<"/admin/members">) {
  const { api } = await requireStaff();
  const params = await props.searchParams;
  const q = typeof params.q === "string" && params.q.trim().length >= 2 ? params.q.trim() : undefined;
  const status = typeof params.status === "string" && params.status ? (params.status as "active" | "suspended" | "pending_verification" | "closed") : undefined;
  const cursor = typeof params.cursor === "string" ? params.cursor : undefined;
  const { data } = await api.GET("/api/v1/admin/members", { params: { query: { q, status, cursor, limit: 25 } } });
  return (
    <>
      <AdminHeader title="Members" intro="Search by name, username or email. Open a member to suspend, reactivate, change their level or handle a device appeal." />
      <Panel>
        <form className="mb-4 flex flex-wrap items-end gap-3" action="/admin/members">
          <div className="min-w-56 flex-1">
            <label htmlFor="q" className="mb-1 block text-sm font-medium">
              Search
            </label>
            <input id="q" name="q" type="search" defaultValue={q} placeholder="Name, username or email" className={inputClass} />
          </div>
          <div>
            <label htmlFor="status" className="mb-1 block text-sm font-medium">
              Status
            </label>
            <select id="status" name="status" defaultValue={status ?? ""} className={inputClass}>
              <option value="">Any</option>
              <option value="active">Active</option>
              <option value="suspended">Suspended</option>
              <option value="pending_verification">Not confirmed</option>
              <option value="closed">Closed</option>
            </select>
          </div>
          <button type="submit" className="inline-flex min-h-12 items-center rounded-full bg-navy px-6 text-sm font-semibold text-white">
            Search
          </button>
        </form>
        {data && data.items.length > 0 ? (
          <Table label="Members" head={["Member", "Email", "Role", "Status", "Board", "Joined"]}>
            {data.items.map((m) => (
              <tr key={m.id}>
                <td>
                  <Link href={`/admin/members/${m.id}`} className="font-semibold text-accent underline-offset-4 hover:underline">
                    {m.display_name}
                  </Link>
                  <span className="block text-xs text-muted">@{m.username}</span>
                </td>
                <td className="text-muted">{m.email}</td>
                <td>{m.role.replace("_", " ")}</td>
                <td>
                  <Pill tone={STATUS_TONE[m.account_status]}>{m.account_status.replace("_", " ")}</Pill>
                </td>
                <td className="text-muted">{m.group?.name ?? "—"}</td>
                <td className="whitespace-nowrap text-muted">{when(m.created_at)}</td>
              </tr>
            ))}
          </Table>
        ) : (
          <Empty>No members match.</Empty>
        )}
        {data?.next_cursor ? (
          <Link
            href={`/admin/members?${new URLSearchParams({ ...(q ? { q } : {}), ...(status ? { status } : {}), cursor: data.next_cursor }).toString()}`}
            className="mt-3 inline-flex min-h-11 items-center text-sm font-semibold text-accent underline-offset-4 hover:underline"
          >
            Next page
          </Link>
        ) : null}
      </Panel>
    </>
  );
}
