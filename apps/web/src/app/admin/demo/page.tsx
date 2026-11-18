import type { Metadata } from "next";
import { AdminHeader, Panel } from "@/components/admin/ui";
import { requireAdmin } from "@/lib/api/server";

export const metadata: Metadata = { title: "Reorganisation demo" };

type Seat = { index: number; role: string; branch: string; label: string };

const ROLE: Record<string, string> = { legend: "Legend", guide: "Guide", builder: "Builder", spark: "Spark" };

function Tree({ seats, title }: { seats: Seat[]; title: string }) {
  const tiers = [1, 2, 4, 8];
  let start = 0;
  return (
    <Panel title={title}>
      <div className="grid gap-2" role="list" aria-label={title}>
        {tiers.map((size) => {
          const row = seats.slice(start, start + size);
          start += size;
          return (
            <div key={size} className="flex justify-center gap-1.5">
              {row.map((s) => (
                <span
                  key={s.index}
                  role="listitem"
                  title={`${ROLE[s.role] ?? s.role}: ${s.label}`}
                  className="grid min-w-0 flex-1 place-items-center rounded-lg bg-ink px-1 py-2 text-center text-xs font-semibold ring-1 ring-line-strong"
                  style={{ maxWidth: size === 8 ? "3.5rem" : "6rem" }}
                >
                  <span className="sr-only">{ROLE[s.role] ?? s.role} </span>
                  {s.label}
                </span>
              ))}
            </div>
          );
        })}
      </div>
    </Panel>
  );
}

/** PRD §10: the reorganisation is shown on fictional data only. Nothing here touches real boards. */
export default async function DemoPage() {
  const { api } = await requireAdmin();
  const { data } = await api.GET("/api/v1/admin/reorganisation-demo");
  if (!data) throw new Error("Demo unavailable");
  return (
    <>
      <AdminHeader title="Reorganisation demo" intro={data.note} />
      <div className="grid gap-4">
        <Tree seats={data.original} title="Before: one board (fictional members)" />
        <div className="grid gap-4 lg:grid-cols-2">
          <Tree seats={data.left_board} title="After: left board" />
          <Tree seats={data.right_board} title="After: right board" />
        </div>
      </div>
      <p className="mt-4 max-w-prose text-sm text-muted">
        This is an illustration only. Real seat changes are made one at a time through seat proposals, each approved by a second administrator.
      </p>
    </>
  );
}
