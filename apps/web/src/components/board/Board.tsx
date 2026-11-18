"use client";

import { useId, useRef, useState } from "react";
import type { BoardView, MemberCard, SeatView } from "@/lib/api/types";
import { ROLE_LABEL, STATUS_LABEL, branchTiers, legendSeat, shortName } from "@/lib/board";
import { SeatCircle } from "./SeatCircle";
import { BoardLegend } from "./BoardLegend";
import { MemberCardDialog } from "@/components/member-card/MemberCardDialog";
import { GridIcon, ListIcon } from "@/components/ui/icons";

type Props = {
  board: BoardView;
  /** Member cards the viewer may open, keyed by seat index. */
  cards: Partial<Record<number, MemberCard>>;
};

/* Each branch draws three tier rows of fixed height so the decorative
   connector lines can be placed without measuring the DOM. */
const ROW = 104;
const GAP = 24;
const BRANCH_HEIGHT = ROW * 3 + GAP * 2;
const CIRCLE = 56;

function Connectors({ tiers }: { tiers: SeatView[][] }) {
  const lines: { x1: number; y1: number; x2: number; y2: number }[] = [];
  for (let t = 0; t < tiers.length - 1; t++) {
    const parents = tiers[t]?.length ?? 0;
    const children = tiers[t + 1]?.length ?? 0;
    for (let c = 0; c < children; c++) {
      const p = Math.floor(c / 2);
      lines.push({
        x1: ((p + 0.5) / parents) * 100,
        y1: t * (ROW + GAP) + CIRCLE,
        x2: ((c + 0.5) / children) * 100,
        y2: (t + 1) * (ROW + GAP),
      });
    }
  }
  return (
    <svg
      className="pointer-events-none absolute inset-x-0 top-0 h-full w-full"
      viewBox={`0 0 100 ${BRANCH_HEIGHT}`}
      preserveAspectRatio="none"
      aria-hidden="true"
      focusable="false"
    >
      {lines.map((l, i) => (
        <line
          key={i}
          {...l}
          stroke="var(--color-line-strong)"
          strokeOpacity={0.55}
          strokeWidth={1.5}
          vectorEffect="non-scaling-stroke"
        />
      ))}
    </svg>
  );
}

/** Extra words for screen readers, after the visible initials, role and name. */
function seatDetails(seat: SeatView, mine: boolean): string {
  const where = seat.branch === "centre" ? "top of the board" : `${seat.branch} branch, ${seat.position} of ${seat.of}`;
  const status = seat.review
    ? `${seat.review.type_name}: ${STATUS_LABEL[seat.status].toLowerCase()}`
    : STATUS_LABEL[seat.status];
  return `, ${where}, ${status}${mine ? ", you" : ""}`;
}

function SeatButton({ seat, mine, onOpen }: { seat: SeatView; mine: boolean; onOpen: (s: SeatView, el: HTMLButtonElement) => void }) {
  const occupied = seat.occupant !== null;
  const nameLine = seat.occupant ? shortName(seat.occupant.display_name) : "Open";
  const content = (
    <>
      <SeatCircle seat={seat} size={seat.index === 1 ? "lg" : "md"} />
      <span className="mt-1.5 block max-w-full truncate text-[11px] font-medium uppercase tracking-wider text-muted">
        {ROLE_LABEL[seat.role]}
      </span>
      <span className={`block max-w-full truncate text-[13px] ${occupied ? "text-white" : "text-open"}`}>
        {nameLine}
      </span>
      <span className="sr-only">{seatDetails(seat, mine)}</span>
    </>
  );
  const base =
    "flex w-full min-w-11 max-w-[5.5rem] flex-col items-center rounded-xl px-1 pt-0 pb-1 text-center";
  if (!occupied) {
    // Open seats reveal nothing and open nothing (PRD §7.1).
    return (
      <div role="img" aria-label={seat.accessible_label} className={base}>
        {content}
      </div>
    );
  }
  return (
    <button
      type="button"
      data-seat={seat.index}
      onClick={(e) => onOpen(seat, e.currentTarget)}
      className={`${base} cursor-pointer transition-colors hover:bg-panel/60 ${mine ? "bg-panel/50 ring-1 ring-gold/60" : ""}`}
    >
      {content}
    </button>
  );
}

export function Board({ board, cards }: Props) {
  const [view, setView] = useState<"tree" | "list">("tree");
  const [card, setCard] = useState<MemberCard | null>(null);
  const opener = useRef<HTMLButtonElement | null>(null);
  const headingId = useId();
  const legend = legendSeat(board.seats);
  const filled = board.seats.filter((s) => s.occupant).length;

  function open(seat: SeatView, el: HTMLButtonElement) {
    opener.current = el;
    setCard(cards[seat.index] ?? null);
  }

  function renderBranch(branch: "left" | "right") {
    const tiers = branchTiers(board.seats, branch);
    const title = branch === "left" ? "Left branch" : "Right branch";
    const guide = tiers[0]?.[0]?.occupant;
    return (
      <section aria-labelledby={`${headingId}-${branch}`} className="rounded-card bg-panel/40 px-2 pt-3 pb-4">
        <h3 id={`${headingId}-${branch}`} className="mb-3 px-2 text-xs font-semibold uppercase tracking-widest text-muted">
          {title}
          {guide ? <span className="normal-case tracking-normal"> · led by {shortName(guide.display_name)}</span> : null}
        </h3>
        <div className="relative" style={{ height: BRANCH_HEIGHT }}>
          <Connectors tiers={tiers} />
          <ol className="relative grid h-full" style={{ gridTemplateRows: `repeat(3, ${ROW}px)`, rowGap: GAP }}>
            {tiers.map((tier, t) => (
              <li key={t} aria-label={`${ROLE_LABEL[tier[0]?.role ?? "spark"]}s`}>
                <ul className="grid h-full items-start justify-items-center" style={{ gridTemplateColumns: `repeat(${tier.length}, minmax(0, 1fr))` }}>
                  {tier.map((s) => (
                    <li key={s.index} className="flex w-full justify-center">
                      <SeatButton seat={s} mine={s.index === board.my_seat_index} onOpen={open} />
                    </li>
                  ))}
                </ul>
              </li>
            ))}
          </ol>
        </div>
      </section>
    );
  }

  return (
    <section aria-labelledby={headingId} className="@container">
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 id={headingId} className="font-display text-2xl font-semibold text-white">
            {board.group.name}
          </h2>
          <p className="text-sm text-muted">
            {board.group.level.display_name} · {filled} of 15 positions filled
          </p>
        </div>
        <div role="group" aria-label="Board view" className="inline-flex rounded-xl border border-line-strong p-1">
          {(["tree", "list"] as const).map((v) => (
            <button
              key={v}
              type="button"
              aria-pressed={view === v}
              onClick={() => setView(v)}
              className={`inline-flex min-h-11 items-center gap-2 rounded-lg px-3 text-sm font-medium ${
                view === v ? "bg-gold text-ink" : "text-muted hover:text-white"
              }`}
            >
              {v === "tree" ? <GridIcon size={16} /> : <ListIcon size={16} />}
              {v === "tree" ? "Board" : "List"}
            </button>
          ))}
        </div>
      </div>

      {view === "tree" ? (
        <div>
          <div className="flex justify-center">
            <SeatButton seat={legend} mine={legend.index === board.my_seat_index} onOpen={open} />
          </div>
          {/* Legend → two Guides, drawn only when the branches sit side by side. */}
          <svg className="mx-auto hidden h-8 w-1/2 @min-[37.5rem]:block" viewBox="0 0 100 32" preserveAspectRatio="none" aria-hidden="true" focusable="false">
            <path d="M50 0V14M0 14H100M0 14V32M100 14V32" fill="none" stroke="var(--color-line-strong)" strokeOpacity={0.55} strokeWidth={1.5} vectorEffect="non-scaling-stroke" />
          </svg>
          <div className="mt-4 grid gap-4 @min-[37.5rem]:mt-0 @min-[37.5rem]:grid-cols-2">
            {renderBranch("left")}
            {renderBranch("right")}
          </div>
        </div>
      ) : (
        <BoardList board={board} onOpen={open} />
      )}

      <BoardLegend />

      <MemberCardDialog
        card={card}
        onClose={() => {
          setCard(null);
          opener.current?.focus();
        }}
      />
    </section>
  );
}

function BoardList({ board, onOpen }: { board: BoardView; onOpen: (s: SeatView, el: HTMLButtonElement) => void }) {
  return (
    <div className="overflow-x-auto rounded-card border border-line" tabIndex={0} role="region" aria-label="Positions table">
      <table className="w-full min-w-[34rem] text-left text-sm">
        <caption className="sr-only">All 15 positions on {board.group.name}</caption>
        <thead className="bg-panel text-xs uppercase tracking-wider text-muted">
          <tr>
            <th scope="col" className="px-3 py-2.5">Seat</th>
            <th scope="col" className="px-3 py-2.5">Role</th>
            <th scope="col" className="px-3 py-2.5">Branch</th>
            <th scope="col" className="px-3 py-2.5">Member</th>
            <th scope="col" className="px-3 py-2.5">Status</th>
          </tr>
        </thead>
        <tbody>
          {board.seats.map((s) => (
            <tr key={s.index} className="border-t border-line">
              <td className="px-3 py-2 tabular-nums text-muted">{s.index}</td>
              <td className="px-3 py-2">{ROLE_LABEL[s.role]}</td>
              <td className="px-3 py-2 text-muted">{s.branch === "centre" ? "Top" : s.branch === "left" ? "Left" : "Right"}</td>
              <td className="px-3 py-2">
                {s.occupant ? (
                  <button type="button" onClick={(e) => onOpen(s, e.currentTarget)} className="min-h-11 text-left font-medium text-gold underline-offset-4 hover:underline">
                    {s.occupant.display_name}
                    {s.index === board.my_seat_index ? <span className="text-muted"> (you)</span> : null}
                  </button>
                ) : (
                  <span className="text-open">Open position</span>
                )}
              </td>
              <td className="px-3 py-2">
                {s.review ? `${s.review.type_name}: ${STATUS_LABEL[s.status].toLowerCase()}` : STATUS_LABEL[s.status]}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
