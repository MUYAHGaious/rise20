import type { Metadata } from "next";
import Link from "next/link";
import { ActionForm } from "@/components/admin/ActionForm";
import { AdminHeader, Empty, Panel, Pill, when } from "@/components/admin/ui";
import { requireAdmin } from "@/lib/api/server";

export const metadata: Metadata = { title: "Account closures" };

export default async function ClosuresPage() {
  const { api } = await requireAdmin();
  const { data } = await api.GET("/api/v1/admin/closure-requests");
  const items = data?.items ?? [];
  return (
    <>
      <AdminHeader
        title="Account closures"
        intro="Completing a closure removes the member’s contact details and personal information, frees their seat and signs them out everywhere. Their chat messages stay, shown as “Former member”. This can’t be undone."
      />
      {items.length === 0 ? (
        <Panel>
          <Empty>No closure requests.</Empty>
        </Panel>
      ) : (
        <div className="grid gap-4">
          {items.map((c) => (
            <Panel key={c.id}>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="font-semibold">
                    {c.status === "completed" ? (
                      c.member.display_name
                    ) : (
                      <Link href={`/admin/members/${c.member.member_id}`} className="text-accent underline-offset-4 hover:underline">
                        {c.member.display_name}
                      </Link>
                    )}
                  </p>
                  <p className="text-sm text-muted">Requested {when(c.created_at)}</p>
                </div>
                <Pill tone={c.status === "pending" ? "warn" : c.status === "completed" ? "neutral" : "bad"}>{c.status}</Pill>
              </div>
              {c.reason ? <p className="mt-3 border-l-2 border-line-strong pl-4">Member’s reason: {c.reason}</p> : null}
              {c.processed_by ? (
                <p className="mt-2 text-sm text-muted">
                  Processed by {c.processed_by.display_name} on {when(c.processed_at)}
                  {c.note ? `: ${c.note}` : ""}
                </p>
              ) : null}
              {c.status === "pending" ? (
                <div className="mt-4 border-t border-line pt-4">
                  <ActionForm
                    path={`/api/v1/admin/closure-requests/${c.id}/decision`}
                    fields={[
                      {
                        name: "decision",
                        label: "Decision",
                        type: "select",
                        options: [
                          { value: "complete", label: "Close the account permanently" },
                          { value: "reject", label: "Reject the request" },
                        ],
                      },
                      { name: "note", label: "Note (kept in the audit log, sent to the member)", type: "textarea", required: true },
                    ]}
                    submitLabel="Record decision"
                    tone="danger"
                    done="Done."
                  />
                </div>
              ) : null}
            </Panel>
          ))}
        </div>
      )}
    </>
  );
}
