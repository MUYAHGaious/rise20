import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Emblem, LEVEL_EMBLEM } from "@/components/brand/Emblem";
import { SeatCircle } from "@/components/board/SeatCircle";
import { ROLE_LABEL, branchTiers, legendSeat, shortName } from "@/lib/board";
import { getOptionalMember, isStaff, serverApi } from "@/lib/api/server";
import type { SeatView } from "@/lib/api/types";

export const metadata: Metadata = { title: "Board" };

/** A board anyone can look at with just the link - no sign-in (share link). */
export default async function PublicBoardPage(props: PageProps<"/board/[id]">) {
  const { id } = await props.params;
  const api = await serverApi();
  const [{ data: board }, me] = await Promise.all([
    api.GET("/api/v1/boards/{group_id}", {
      params: { path: { group_id: id } },
    }),
    getOptionalMember(),
  ]);
  if (!board) notFound();

  // The public seats carry everything a visitor may see; `review` is member-only.
  const seats: SeatView[] = board.seats.map((s) => ({ ...s, review: null }));
  const legend = legendSeat(seats);
  const filled = board.filled;

  function renderHalf(branch: "left" | "right") {
    const tiers = branchTiers(seats, branch);
    const guide = tiers[0]?.[0]?.occupant;
    const branchFilled = tiers.flat().filter((s) => s.occupant).length;
    const columns = branch === "left" ? [...tiers].reverse() : tiers;
    return (
      <section key={branch} className="min-w-0 flex-1">
        <p className="mb-1 text-center text-[11px] text-muted">
          {guide ? `Led by ${shortName(guide.display_name)} · ` : ""}
          {branchFilled} of 7
        </p>
        <div className="grid grid-cols-3 items-center gap-x-1">
          {columns.map((tier, t) => (
            <ul key={t} className="grid justify-items-center gap-y-2 py-1">
              {tier.map((s) => (
                <li key={s.index} className="flex w-full flex-col items-center px-1">
                  <SeatCircle seat={s} size={s.index === 1 ? "lg" : "md"} still />
                  <span className={`mt-1.5 block max-w-full truncate text-[13px] leading-tight font-semibold ${s.occupant ? "text-fg" : "text-muted"}`}>
                    {s.occupant ? shortName(s.occupant.display_name) : "Open"}
                  </span>
                  <span className="block max-w-full truncate text-[11px] leading-tight text-muted">
                    {ROLE_LABEL[s.role]}
                  </span>
                </li>
              ))}
            </ul>
          ))}
        </div>
      </section>
    );
  }

  return (
    <main
      data-level={board.group.level.code}
      className="mx-auto grid w-full max-w-5xl gap-5 px-4 py-8 sm:px-6"
    >
      <div className="board-chrome relative">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="text-sm font-medium text-muted">RISE 20 · shared board</p>
            <h1 className="font-display text-2xl font-bold tracking-tight sm:text-3xl">
              {board.group.name}
            </h1>
            <p className="board-level-pill mt-2 inline-flex items-center gap-2 rounded-full border py-1 pr-3 pl-1.5 text-sm font-semibold">
              <Emblem name={LEVEL_EMBLEM[board.group.level.code] ?? "star"} size={26} />
              {board.group.level.display_name} level
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {me ? (
              <>
                {isStaff(me.role) ? (
                  <Link
                    href={`/admin/boards/${id}`}
                    className="inline-flex min-h-11 items-center rounded-full border border-line-strong px-4 text-sm font-semibold text-fg hover:bg-ink"
                  >
                    Manage board
                  </Link>
                ) : null}
                <Link
                  href="/home"
                  className="inline-flex min-h-11 items-center rounded-full bg-navy px-5 text-sm font-semibold text-white hover:opacity-90"
                >
                  Dashboard
                </Link>
              </>
            ) : (
              <Link
                href="/sign-in"
                className="inline-flex min-h-11 items-center rounded-full bg-navy px-5 text-sm font-semibold text-white hover:opacity-90"
              >
                Join RISE 20
              </Link>
            )}
          </div>
        </div>
        <div className="mt-5">
          <div className="flex items-baseline justify-between text-sm">
            <p className="font-medium">
              {board.confirmed} confirmed, {filled} of 15 filled
            </p>
            <p className="text-muted">{15 - filled} open</p>
          </div>
          <div aria-hidden="true" className="mt-2 grid grid-cols-[repeat(15,minmax(0,1fr))] gap-1">
            {seats.map((s) => (
              <span
                key={s.index}
                className={`h-2 rounded-full ${s.status === "confirmed" ? "bg-gold" : s.occupant ? "bg-gold/45" : "bg-line"}`}
              />
            ))}
          </div>
        </div>
      </div>

      <div className="board-stage board-level-surface min-w-0 rounded-2xl border p-4 sm:p-6">
        <div className="min-h-0 flex-1 overflow-auto pb-2" role="region" aria-label="Board wheel" tabIndex={0}>
          <p className="portrait-only mb-2 text-center text-xs text-muted">The board is sideways — scroll to explore</p>
          <div className="board-wheel flex items-center gap-2 py-2 pt-7">
            {renderHalf("left")}
            <div className="flex shrink-0 flex-col items-center px-1">
              <SeatCircle seat={legend} size="lg" still />
              <span className="mt-1.5 block max-w-full truncate text-[13px] leading-tight font-semibold text-fg">
                {legend.occupant ? shortName(legend.occupant.display_name) : "Open"}
              </span>
              <span className="block text-[11px] leading-tight text-muted">Legend</span>
            </div>
            {renderHalf("right")}
          </div>
        </div>
      </div>

      <p className="text-center text-sm text-muted">
        RISE 20 — fill it, split it, move up.{" "}
        {me ? (
          <Link href={`/board?group=${id}`} className="font-semibold text-accent underline-offset-4 hover:underline">
            Open in My Board
          </Link>
        ) : (
          <Link href="/register" className="font-semibold text-accent underline-offset-4 hover:underline">
            Get an invitation and join
          </Link>
        )}
      </p>
    </main>
  );
}
