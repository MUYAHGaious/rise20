import type { Metadata } from "next";
import Link from "next/link";
import { ActionForm, REASON } from "@/components/admin/ActionForm";
import { AdminHeader, Empty, Panel, Pill, Table, when } from "@/components/admin/ui";
import { requireAdmin } from "@/lib/api/server";

export const metadata: Metadata = { title: "Boards" };

const LEVELS = ["GENESIS", "IGNITE", "ASCEND", "SUMMIT", "APEX"];

export default async function AdminBoardsPage() {
  const { api } = await requireAdmin();
  const { data } = await api.GET("/api/v1/admin/groups");
  const items = data?.items ?? [];
  return (
    <>
      <AdminHeader title="Boards" intro="Each board has 15 seats. Seats are filled or freed through seat proposals, which a second administrator approves." />
      <div className="grid gap-4 lg:grid-cols-[1fr_20rem]">
        <Panel title="All boards">
          {items.length > 0 ? (
            <Table label="Boards" head={["Board", "Level", "Status", "Seats", "Created"]}>
              {items.map((g) => (
                <tr key={g.id}>
                  <td>
                    <Link href={`/admin/boards/${g.id}`} className="font-semibold text-accent underline-offset-4 hover:underline">
                      {g.name}
                    </Link>
                  </td>
                  <td>{g.level.display_name}</td>
                  <td>
                    <Pill tone={g.status === "active" ? "good" : g.status === "draft" ? "warn" : "neutral"}>{g.status}</Pill>
                  </td>
                  <td className="tabular-nums">{g.seats_filled} / 15</td>
                  <td className="whitespace-nowrap text-muted">{when(g.created_at)}</td>
                </tr>
              ))}
            </Table>
          ) : (
            <Empty>No boards yet. Create the first one.</Empty>
          )}
        </Panel>
        <Panel title="New board">
          <ActionForm
            path="/api/v1/admin/groups"
            fields={[
              { name: "name", label: "Name", type: "text", required: true },
              { name: "level_code", label: "Level", type: "select", options: LEVELS.map((l) => ({ value: l, label: l })) },
              REASON,
            ]}
            submitLabel="Create board"
            done="Board created as a draft."
          />
        </Panel>
      </div>
    </>
  );
}
