import type { Metadata } from "next";
import Link from "next/link";
import { ActionForm, REASON } from "@/components/admin/ActionForm";
import { AdminHeader, Empty, Panel, Pill, when } from "@/components/admin/ui";
import { requireStaff } from "@/lib/api/server";

export const metadata: Metadata = { title: "Moderation" };

const CATEGORY: Record<string, string> = {
  spam: "Spam",
  harassment: "Harassment",
  inappropriate: "Inappropriate",
  privacy: "Privacy",
  other: "Other",
};

const TABS = [
  { value: "open", label: "Open" },
  { value: "actioned", label: "Actioned" },
  { value: "dismissed", label: "Dismissed" },
] as const;

export default async function ModerationPage(props: PageProps<"/admin/moderation">) {
  const { api } = await requireStaff();
  const params = await props.searchParams;
  const status = TABS.find((t) => t.value === params.status)?.value ?? "open";
  const { data } = await api.GET("/api/v1/admin/reports", { params: { query: { status, limit: 50 } } });
  const items = data?.items ?? [];
  return (
    <>
      <AdminHeader title="Moderation" intro="Reports from members about messages or people. Act on the report, then close it with a note the reporter will see." />
      <nav aria-label="Report status" className="mb-4 flex gap-2">
        {TABS.map((t) => (
          <Link
            key={t.value}
            href={`/admin/moderation?status=${t.value}`}
            aria-current={t.value === status ? "page" : undefined}
            className={`inline-flex min-h-11 items-center rounded-full px-4 text-sm font-semibold ${t.value === status ? "bg-navy text-white" : "bg-surface text-muted ring-1 ring-line-strong hover:text-fg"}`}
          >
            {t.label}
          </Link>
        ))}
      </nav>
      {items.length === 0 ? (
        <Panel>
          <Empty>{status === "open" ? "No open reports. The queue is clear." : "Nothing here yet."}</Empty>
        </Panel>
      ) : (
        <div className="grid gap-4">
          {items.map((r) => (
            <Panel key={r.id}>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="font-semibold">
                    {r.target_type === "message" ? "Message" : "Member"} reported for {CATEGORY[r.category]?.toLowerCase() ?? r.category}
                  </p>
                  <p className="text-sm text-muted">
                    By {r.reporter.display_name} on {when(r.created_at)}
                    {r.target_member ? (
                      <>
                        {" "}
                        about{" "}
                        <Link href={`/admin/members/${r.target_member.member_id}`} className="font-semibold text-accent underline-offset-4 hover:underline">
                          {r.target_member.display_name}
                        </Link>
                      </>
                    ) : null}
                  </p>
                </div>
                <Pill tone={r.status === "open" ? "warn" : r.status === "actioned" ? "good" : "neutral"}>{r.status}</Pill>
              </div>
              {r.target_message_excerpt ? <blockquote className="mt-3 border-l-2 border-line-strong pl-4 whitespace-pre-wrap">{r.target_message_excerpt}</blockquote> : null}
              {r.details ? <p className="mt-2 text-sm">Reporter’s note: {r.details}</p> : null}
              {r.status !== "open" ? (
                <p className="mt-3 text-sm text-muted">
                  Closed by {r.handled_by?.display_name ?? "staff"} on {when(r.handled_at)}
                  {r.outcome_note ? `: ${r.outcome_note}` : ""}
                </p>
              ) : (
                <div className="mt-4 grid gap-4 border-t border-line pt-4 lg:grid-cols-2">
                  {r.target_member ? (
                    <ActionForm
                      title="Take action"
                      path="/api/v1/admin/moderation-actions"
                      extra={{ target_member_id: r.target_member.member_id, target_message_id: r.target_message_id, report_id: r.id }}
                      fields={[
                        {
                          name: "action",
                          label: "Action",
                          type: "select",
                          options: [
                            ...(r.target_message_id ? [{ value: "hide_message", label: "Hide the message" }] : []),
                            { value: "warn", label: "Send a warning" },
                            { value: "restrict_chat", label: "Pause chat access" },
                          ],
                        },
                        { name: "expires_at", label: "Until (optional, for a pause)", type: "datetime-local" },
                        REASON,
                      ]}
                      submitLabel="Apply"
                      done="Applied. The member has been told."
                    />
                  ) : null}
                  <ActionForm
                    title="Close the report"
                    path={`/api/v1/admin/reports/${r.id}/resolve`}
                    fields={[
                      {
                        name: "outcome",
                        label: "Outcome",
                        type: "select",
                        options: [
                          { value: "actioned", label: "Action taken" },
                          { value: "dismissed", label: "No action needed" },
                        ],
                      },
                      { name: "note", label: "Note for the reporter", type: "textarea", required: true },
                    ]}
                    submitLabel="Close report"
                    tone="quiet"
                    done="Report closed."
                  />
                </div>
              )}
            </Panel>
          ))}
        </div>
      )}
    </>
  );
}
