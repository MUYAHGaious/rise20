import type { Metadata } from "next";
import Link from "next/link";
import { ActionForm } from "@/components/admin/ActionForm";
import { AdminHeader, Empty, Panel, Pill, when } from "@/components/admin/ui";
import { requireAdmin } from "@/lib/api/server";

export const metadata: Metadata = { title: "Seat proposals" };

const TABS = [
  { value: "pending", label: "Waiting" },
  { value: "applied", label: "Applied" },
  { value: "rejected", label: "Rejected" },
  { value: "cancelled", label: "Cancelled" },
] as const;

export default async function ProposalsPage(props: PageProps<"/admin/proposals">) {
  const { api, me } = await requireAdmin();
  const params = await props.searchParams;
  const status = TABS.find((t) => t.value === params.status)?.value ?? "pending";
  const { data } = await api.GET("/api/v1/admin/assignment-proposals", { params: { query: { status, limit: 50 } } });
  const items = data?.items ?? [];
  return (
    <>
      <AdminHeader title="Seat proposals" intro="Every seat change is proposed by one administrator and approved by another before it applies. Nothing moves automatically." />
      <nav aria-label="Proposal status" className="mb-4 flex flex-wrap gap-2">
        {TABS.map((t) => (
          <Link
            key={t.value}
            href={`/admin/proposals?status=${t.value}`}
            aria-current={t.value === status ? "page" : undefined}
            className={`inline-flex min-h-11 items-center rounded-full px-4 text-sm font-semibold ${t.value === status ? "bg-navy text-white" : "bg-surface text-muted ring-1 ring-line-strong hover:text-fg"}`}
          >
            {t.label}
          </Link>
        ))}
      </nav>
      {items.length === 0 ? (
        <Panel>
          <Empty>{status === "pending" ? "No proposals are waiting." : "Nothing here yet."}</Empty>
        </Panel>
      ) : (
        <div className="grid gap-4">
          {items.map((p) => {
            const mine = p.proposed_by.member_id === me.id;
            return (
              <Panel key={p.id}>
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <p className="font-semibold">
                      {p.action === "assign" ? `Seat ${p.member?.display_name ?? "a member"} in seat ${p.seat_index}` : `Free seat ${p.seat_index}`} on{" "}
                      <Link href={`/admin/boards/${p.group.id}`} className="text-accent underline-offset-4 hover:underline">
                        {p.group.name}
                      </Link>
                    </p>
                    <p className="text-sm text-muted">
                      Proposed by {mine ? "you" : p.proposed_by.display_name} on {when(p.proposed_at)}
                    </p>
                  </div>
                  <Pill tone={p.status === "applied" ? "good" : p.status === "pending" ? "warn" : "neutral"}>{p.status}</Pill>
                </div>
                <p className="mt-3 border-l-2 border-line-strong pl-4">Reason: {p.reason}</p>
                {p.reviewed_by ? (
                  <p className="mt-2 text-sm text-muted">
                    Reviewed by {p.reviewed_by.display_name} on {when(p.reviewed_at)}
                    {p.review_note ? `: ${p.review_note}` : ""}
                  </p>
                ) : null}
                {p.status === "pending" ? (
                  <div className="mt-4 border-t border-line pt-4">
                    {mine ? (
                      <ActionForm path={`/api/v1/admin/assignment-proposals/${p.id}/cancel`} fields={[]} submitLabel="Cancel my proposal" tone="quiet" done="Cancelled." />
                    ) : (
                      <ActionForm
                        path={`/api/v1/admin/assignment-proposals/${p.id}/decision`}
                        fields={[
                          {
                            name: "decision",
                            label: "Decision",
                            type: "select",
                            options: [
                              { value: "approve", label: "Approve and apply" },
                              { value: "reject", label: "Reject" },
                            ],
                          },
                          { name: "note", label: "Note (optional)", type: "textarea" },
                        ]}
                        submitLabel="Record decision"
                        done="Decision recorded."
                      />
                    )}
                  </div>
                ) : null}
              </Panel>
            );
          })}
        </div>
      )}
    </>
  );
}
