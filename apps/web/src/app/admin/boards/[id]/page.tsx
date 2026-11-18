import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ActionForm, REASON } from "@/components/admin/ActionForm";
import { RemoveReviewer } from "@/components/admin/RemoveReviewer";
import { AdminHeader, Panel, Pill, Table } from "@/components/admin/ui";
import { requireAdmin } from "@/lib/api/server";

export const metadata: Metadata = { title: "Board" };

const ROLE: Record<string, string> = { legend: "Legend", guide: "Guide", builder: "Builder", spark: "Spark" };

export default async function AdminBoardPage(props: PageProps<"/admin/boards/[id]">) {
  const { id } = await props.params;
  const { api } = await requireAdmin();
  const [{ data: g }, { data: positions }, { data: members }] = await Promise.all([
    api.GET("/api/v1/admin/groups/{group_id}", { params: { path: { group_id: id } } }),
    api.GET("/api/v1/groups/{group_id}/positions", { params: { path: { group_id: id } } }),
    api.GET("/api/v1/admin/members", { params: { query: { status: "active", limit: 100 } } }),
  ]);
  if (!g) notFound();
  const seats = positions?.items ?? [];
  const unseated = (members?.items ?? []).filter((m) => !m.group);
  const open = seats.filter((s) => !s.occupant);
  const taken = seats.filter((s) => s.occupant);
  return (
    <>
      <Link href="/admin/boards" className="mb-3 inline-flex min-h-11 items-center text-sm font-semibold text-accent underline-offset-4 hover:underline">
        ← All boards
      </Link>
      <AdminHeader title={g.name} intro={`${g.level.display_name} level · ${g.seats_filled} of 15 seats filled`} action={<Pill tone={g.status === "active" ? "good" : "warn"}>{g.status}</Pill>} />
      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="Seats" className="lg:col-span-2">
          <Table label="Seats" head={["Seat", "Role", "Member", "Review"]}>
            {seats.map((s) => (
              <tr key={s.index}>
                <td className="tabular-nums">{s.index}</td>
                <td>
                  {ROLE[s.role] ?? s.role}
                  {s.branch !== "centre" ? <span className="text-muted"> · {s.branch}</span> : null}
                </td>
                <td>{s.occupant ? s.occupant.display_name : <span className="text-muted">Open</span>}</td>
                <td>{s.occupant ? <Pill tone={s.status === "confirmed" ? "good" : s.status === "declined" ? "bad" : "warn"}>{s.status}</Pill> : null}</td>
              </tr>
            ))}
          </Table>
        </Panel>

        <Panel title="Propose a seat change">
          <p className="mb-3 text-sm text-muted">A different administrator must approve it on the Seat proposals page before it applies.</p>
          {open.length > 0 && unseated.length > 0 ? (
            <ActionForm
              title="Fill an open seat"
              path="/api/v1/admin/assignment-proposals"
              extra={{ group_id: g.id, action: "assign" }}
              fields={[
                { name: "seat_index", label: "Seat", type: "select", options: open.map((s) => ({ value: String(s.index), label: `Seat ${s.index}, ${ROLE[s.role] ?? s.role}` })) },
                { name: "member_id", label: "Member", type: "select", options: unseated.map((m) => ({ value: m.id, label: `${m.display_name} (@${m.username})` })) },
                REASON,
              ]}
              submitLabel="Propose"
              done="Proposal sent for approval."
            />
          ) : (
            <p className="text-sm text-muted">{open.length === 0 ? "Every seat is filled." : "Every active member already has a seat."}</p>
          )}
          {taken.length > 0 ? (
            <div className="mt-5 border-t border-line pt-4">
              <ActionForm
                title="Free a seat"
                path="/api/v1/admin/assignment-proposals"
                extra={{ group_id: g.id, action: "vacate" }}
                fields={[{ name: "seat_index", label: "Seat", type: "select", options: taken.map((s) => ({ value: String(s.index), label: `Seat ${s.index}, ${s.occupant?.display_name ?? ""}` })) }, REASON]}
                submitLabel="Propose"
                tone="quiet"
                done="Proposal sent for approval."
              />
            </div>
          ) : null}
        </Panel>

        <Panel title="Reviewers">
          <p className="mb-3 text-sm text-muted">Authorised reviewers can confirm or decline status reviews on this board.</p>
          {g.reviewers.length > 0 ? (
            <ul className="mb-4 grid gap-2">
              {g.reviewers.map((r) => (
                <li key={r.member_id} className="flex items-center justify-between gap-3 rounded-xl bg-ink px-4 py-2">
                  <span>{r.display_name}</span>
                  <RemoveReviewer groupId={g.id} memberId={r.member_id} name={r.display_name} />
                </li>
              ))}
            </ul>
          ) : (
            <p className="mb-4 text-sm text-muted">No reviewers yet. Moderators and administrators can always review.</p>
          )}
          <ActionForm
            path={`/api/v1/admin/groups/${g.id}/reviewers`}
            fields={[{ name: "member_id", label: "Add reviewer", type: "select", options: (members?.items ?? []).map((m) => ({ value: m.id, label: `${m.display_name} (@${m.username})` })) }, REASON]}
            submitLabel="Add reviewer"
            done="Reviewer added."
          />
        </Panel>

        <Panel title="Board settings">
          <ActionForm
            method="PATCH"
            path={`/api/v1/admin/groups/${g.id}`}
            fields={[
              { name: "name", label: "Name", type: "text", defaultValue: g.name, required: true },
              {
                name: "status",
                label: "Status",
                type: "select",
                defaultValue: g.status,
                options: [
                  { value: "draft", label: "Draft" },
                  { value: "active", label: "Active" },
                  { value: "archived", label: "Archived" },
                ],
              },
              REASON,
            ]}
            submitLabel="Save"
            done="Saved."
          />
        </Panel>
      </div>
    </>
  );
}
