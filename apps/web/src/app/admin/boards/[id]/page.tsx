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
  const [{ data: g }, { data: boardData }, { data: members }] = await Promise.all([
    api.GET("/api/v1/admin/groups/{group_id}", { params: { path: { group_id: id } } }),
    api.GET("/api/v1/groups/{group_id}", { params: { path: { group_id: id } } }),
    api.GET("/api/v1/admin/members", { params: { query: { status: "active", limit: 100 } } }),
  ]);
  if (!g) notFound();
  const seats = boardData?.seats ?? [];
  const systemRecipient = boardData?.system_recipient ?? null;
  const seat1 = seats.find((s) => s.index === 1) ?? null;
  const currentLegend = seat1?.occupant ?? null;
  const unseated = (members?.items ?? []).filter((m) => !m.group);
  const notOnThisBoard = (members?.items ?? []).filter((m) => m.group?.id !== g.id);
  const open = seats.filter((s) => !s.occupant);
  const taken = seats.filter((s) => s.occupant);
  return (
    <>
      <Link href="/admin/boards" className="mb-3 inline-flex min-h-11 items-center text-sm font-semibold text-accent underline-offset-4 hover:underline">
        ← All boards
      </Link>
      <AdminHeader title={g.name} intro={`${g.level.display_name} level · ${g.seats_filled} of 15 seats filled`} action={<Pill tone={g.status === "active" ? "good" : "warn"}>{g.status}</Pill>} />
      <div className="grid gap-4 lg:grid-cols-2">
        {systemRecipient ? (
          <Panel title="Level 3 first gift collector" className="lg:col-span-2">
            <p className="text-sm text-muted">
              Gift #1 on this {g.level.display_name} board is routed to{" "}
              <span className="font-semibold text-fg">{systemRecipient.collector.display_name}</span>{" "}
              ({systemRecipient.status === "pending" ? "reserved — awaiting confirmation" : "waiting for the 1st Spark"}).{" "}
              <Link
                href={`/admin/members/${systemRecipient.collector.member_id}`}
                className="font-semibold text-accent underline-offset-4 hover:underline"
              >
                Edit RISE 20 System contact details →
              </Link>
            </p>
          </Panel>
        ) : null}
        <Panel title="Seat or replace Legend (Seat 1)" className="lg:col-span-2">
          <p className="mb-4 text-sm text-muted">
            {currentLegend ? (
              <>
                Seat 1 is currently held by <span className="font-semibold text-fg">{currentLegend.display_name}</span>. Seating a new Legend will move{" "}
                <span className="font-semibold text-fg">{currentLegend.display_name}</span> to an open Spark seat and send their gift to the new Legend.{" "}
                <Link
                  href={`/admin/members/${currentLegend.member_id}`}
                  className="font-semibold text-accent underline-offset-4 hover:underline"
                >
                  Edit {currentLegend.display_name}’s credentials →
                </Link>
              </>
            ) : (
              "Seat 1 is open. Create a verified account or choose an existing member to sit as confirmed Legend on this board."
            )}
          </p>
          <div className="grid gap-6 lg:grid-cols-2">
            <ActionForm
              title="Create new account & seat as Legend"
              path="/api/v1/admin/members"
              extra={{ legend_group_id: g.id, displace_existing_legend: true }}
              fields={[
                { name: "display_name", label: "Display name", type: "text", required: true, placeholder: "e.g. RISE 20 Founder" },
                { name: "username", label: "Username", type: "text", required: true, placeholder: "e.g. rise20ignite" },
                { name: "email", label: "Email", type: "email", required: true, placeholder: "founder@example.com" },
                { name: "password", label: "Password", type: "password", required: true, hint: "At least 12 characters." },
                { name: "country", label: "Country code", type: "text", defaultValue: "CM", required: true, hint: "2-letter code, e.g. CM" },
                { name: "phone", label: "Phone (optional)", type: "text", placeholder: "+237 6XX XX XX XX" },
                { name: "whatsapp", label: "WhatsApp (optional)", type: "text", placeholder: "+237 6XX XX XX XX" },
                REASON,
              ]}
              submitLabel={currentLegend ? "Create & replace Legend" : "Create & seat Legend"}
              done={currentLegend ? `New Legend created and seated. ${currentLegend.display_name} moved to a Spark seat with a pending gift.` : "New Legend created and seated at Seat 1."}
            />
            {notOnThisBoard.length > 0 ? (
              <div className="border-t border-line pt-4 lg:border-t-0 lg:border-l lg:pt-0 lg:pl-6">
                <ActionForm
                  title="Seat an existing member as Legend"
                  path={`/api/v1/admin/groups/${g.id}/legend`}
                  extra={{ displace_existing_legend: true }}
                  fields={[
                    {
                      name: "member_id",
                      label: "Member",
                      type: "select",
                      options: notOnThisBoard.map((m) => ({ value: m.id, label: `${m.display_name} (@${m.username})` })),
                    },
                    REASON,
                  ]}
                  submitLabel={currentLegend ? "Replace Legend" : "Seat Legend"}
                  tone="quiet"
                  done={currentLegend ? `Legend replaced. ${currentLegend.display_name} moved to a Spark seat with a pending gift.` : "Legend seated at Seat 1."}
                />
              </div>
            ) : null}
          </div>
        </Panel>

        <Panel title="Seats" className="lg:col-span-2">
          <Table label="Seats" head={["Seat", "Role", "Member", "Review"]}>
            {seats.map((s) => (
              <tr key={s.index}>
                <td className="tabular-nums">{s.index}</td>
                <td>
                  {ROLE[s.role] ?? s.role}
                  {s.branch !== "centre" ? <span className="text-muted"> · {s.branch}</span> : null}
                </td>
                <td>
                  {s.occupant ? (
                    <Link
                      href={`/admin/members/${s.occupant.member_id}`}
                      className="font-semibold text-accent underline-offset-4 hover:underline"
                    >
                      {s.occupant.display_name}
                    </Link>
                  ) : (
                    <span className="text-muted">Open</span>
                  )}
                </td>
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
                <li key={r.member_id} className="flex items-center justify-between gap-3 border-b border-line py-2">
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
