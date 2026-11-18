import type { Metadata } from "next";
import Link from "next/link";
import { ActionForm } from "@/components/admin/ActionForm";
import { AdminHeader, Empty, Panel, Pill, when } from "@/components/admin/ui";
import { requireStaff } from "@/lib/api/server";

export const metadata: Metadata = { title: "Support requests" };

const STATUS = { open: "Open", in_progress: "In progress", resolved: "Resolved" } as const;
const TOPIC = { account: "Account", technical: "Not working", privacy: "Privacy", other: "Other" } as const;

export default async function AdminSupportPage(props: PageProps<"/admin/support">) {
  const { api } = await requireStaff();
  const params = await props.searchParams;
  const cursor = typeof params.cursor === "string" ? params.cursor : undefined;
  const { data } = await api.GET("/api/v1/admin/support-requests", { params: { query: { cursor, limit: 25 } } });
  const items = data?.items ?? [];
  return (
    <>
      <AdminHeader title="Support requests" intro="Messages sent from the Support page. The resolution note is shown to the member." />
      {items.length === 0 ? (
        <Panel>
          <Empty>No support requests yet.</Empty>
        </Panel>
      ) : (
        <div className="grid gap-4">
          {items.map((r) => (
            <Panel key={r.id}>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="font-semibold">{r.subject}</p>
                  <p className="text-sm text-muted">
                    {TOPIC[r.category]} · from{" "}
                    {r.member ? (
                      <Link href={`/admin/members/${r.member.member_id}`} className="font-semibold text-accent underline-offset-4 hover:underline">
                        {r.member.display_name}
                      </Link>
                    ) : (
                      (r.contact_email ?? "a visitor")
                    )}{" "}
                    · {when(r.created_at)}
                  </p>
                </div>
                <Pill tone={r.status === "resolved" ? "good" : r.status === "in_progress" ? "gold" : "warn"}>{STATUS[r.status]}</Pill>
              </div>
              <p className="mt-3 border-l-2 border-line-strong pl-4 whitespace-pre-wrap">{r.body}</p>
              {r.handled_by ? (
                <p className="mt-2 text-sm text-muted">
                  Handled by {r.handled_by.display_name}
                  {r.resolution_note ? `: ${r.resolution_note}` : ""}
                </p>
              ) : null}
              {r.status !== "resolved" ? (
                <div className="mt-4 border-t border-line pt-4">
                  <ActionForm
                    method="PATCH"
                    path={`/api/v1/admin/support-requests/${r.id}`}
                    fields={[
                      {
                        name: "status",
                        label: "Status",
                        type: "select",
                        defaultValue: r.status === "open" ? "in_progress" : "resolved",
                        options: [
                          { value: "in_progress", label: "In progress" },
                          { value: "resolved", label: "Resolved" },
                        ],
                      },
                      { name: "resolution_note", label: "Reply to the member (optional)", type: "textarea" },
                    ]}
                    submitLabel="Update"
                    done="Updated."
                  />
                </div>
              ) : null}
            </Panel>
          ))}
        </div>
      )}
      {data?.next_cursor ? (
        <Link href={`/admin/support?cursor=${encodeURIComponent(data.next_cursor)}`} className="mt-4 inline-flex min-h-11 items-center text-sm font-semibold text-accent underline-offset-4 hover:underline">
          Older requests
        </Link>
      ) : null}
    </>
  );
}
