"use client";

import NumberFlow from "@number-flow/react";
import Link from "next/link";
import { useEffect, useId, useRef, useState } from "react";
import type { components } from "@/lib/api/schema";
import type { BoardView, MemberCard, SeatStatus, SeatView } from "@/lib/api/types";

type ReviewTypeOut = components["schemas"]["ReviewType"];
import { ROLE_LABEL, STATUS_LABEL, branchTiers, legendSeat, shortName } from "@/lib/board";
import { SeatCircle } from "./SeatCircle";
import { MemberCardDialog } from "@/components/member-card/MemberCardDialog";
import { ChatIcon, ChevronRightIcon, GridIcon, ListIcon } from "@/components/ui/icons";
import { Emblem, LEVEL_EMBLEM } from "@/components/brand/Emblem";
import { LottiePlayer } from "@/components/ui/LottiePlayer";

type Props = {
  board: BoardView;
  /** Member cards the viewer may open, keyed by seat index. */
  cards: Partial<Record<number, MemberCard>>;
  chatHref: string;
  /** Latest live update, announced politely to screen readers and shown above the board. */
  announcement?: string | null;
  reviewTypes?: ReviewTypeOut[];
  canOpenReviews?: boolean;
};

/* Each branch draws three tier rows of fixed height, with a gap between rows
   that holds the connector lines, so lines never cross a name. */
const ROW = 100;
const GAP = 36;
const BRANCH_HEIGHT = ROW * 3 + GAP * 2;

/** Right-angle connectors: down from the parent, across, down to each child. */
function Connectors({ tiers }: { tiers: SeatView[][] }) {
  const paths: { d: string; tier: number }[] = [];
  for (let t = 0; t < tiers.length - 1; t++) {
    const parents = tiers[t]?.length ?? 0;
    const children = tiers[t + 1]?.length ?? 0;
    const top = t * (ROW + GAP) + ROW + 4;
    const bottom = (t + 1) * (ROW + GAP) - 4;
    const mid = (top + bottom) / 2;
    for (let c = 0; c < children; c++) {
      const px = ((Math.floor(c / 2) + 0.5) / parents) * 100;
      const cx = ((c + 0.5) / children) * 100;
      paths.push({ d: `M${px} ${top}V${mid}H${cx}V${bottom}`, tier: t + 2 });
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
      {paths.map((p, i) => (
        <path
          key={i}
          d={p.d}
          className="line-in"
          style={{ animationDelay: `${p.tier * 140}ms` }}
          fill="none"
          stroke="var(--color-line-strong)"
          strokeWidth={1.5}
          strokeLinejoin="round"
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
  // The status this seat had when the page opened; a later change is a live update.
  const [initialStatus] = useState(seat.status);
  const nameLine = seat.occupant ? shortName(seat.occupant.display_name) : "Open";
  const content = (
    <>
      {/* Keyed by status so a live change replays the pop animation. */}
      <SeatCircle key={seat.status} seat={seat} size={seat.index === 1 ? "lg" : "md"} fresh={seat.status !== initialStatus} />
      <span className={`mt-1.5 block max-w-full truncate text-[13px] leading-tight font-semibold ${occupied ? "text-fg" : "text-muted"}`}>
        {nameLine}
      </span>
      <span className="block max-w-full truncate text-[11px] leading-tight text-muted">
        {mine ? "You" : ROLE_LABEL[seat.role]}
      </span>
      <span className="sr-only">
        {mine ? `, ${ROLE_LABEL[seat.role]}` : ""}
        {seatDetails(seat, mine)}
      </span>
    </>
  );
  const base = "seat-in flex w-full min-w-11 max-w-[5.5rem] flex-col items-center rounded-2xl px-1 pb-1 text-center";
  const style = { animationDelay: `${seat.tier * 140 + seat.position * 45}ms` };
  if (!occupied) {
    // Open seats reveal nothing and open nothing (PRD §7.1).
    return (
      <div role="img" aria-label={seat.accessible_label} className={base} style={style}>
        {content}
      </div>
    );
  }
  return (
    <button
      type="button"
      data-seat={seat.index}
      onClick={(e) => onOpen(seat, e.currentTarget)}
      style={style}
      className={`${base} cursor-pointer transition-colors hover:bg-ink ${mine ? "bg-gold/20 ring-1 ring-gold" : ""}`}
    >
      {content}
    </button>
  );
}

const STATUS_ORDER: SeatStatus[] = ["confirmed", "pending", "declined", "open"];
const PANEL = "rounded-[1.75rem] bg-surface shadow-[0_10px_30px_-20px_rgb(16_27_48/0.35)] ring-1 ring-navy/5";

function sampleSeat(status: SeatStatus): SeatView {
  return {
    index: 8,
    role: "spark",
    branch: "left",
    tier: 3,
    position: 1,
    of: 4,
    status,
    occupant: status === "open" ? null : { member_id: "key", display_name: "Key", initials: "AB" },
    review: null,
    accessible_label: "",
  };
}

export function Board({ board, cards, chatHref, announcement = null, reviewTypes = [], canOpenReviews = false }: Props) {
  const [view, setView] = useState<"tree" | "list">("tree");
  const [card, setCard] = useState<MemberCard | null>(null);
  const opener = useRef<HTMLButtonElement | null>(null);
  const headingId = useId();
  const scroller = useRef<HTMLDivElement>(null);
  // On narrow screens the wide board starts centred on the Legend.
  useEffect(() => {
    const el = scroller.current;
    if (el) el.scrollLeft = (el.scrollWidth - el.clientWidth) / 2;
  }, [view]);
  const legend = legendSeat(board.seats);
  const filled = board.seats.filter((s) => s.occupant).length;
  const mine = board.seats.find((s) => s.index === board.my_seat_index) ?? null;
  const count = (st: SeatStatus) => board.seats.filter((s) => s.status === st).length;

  function open(seat: SeatView, el: HTMLButtonElement) {
    opener.current = el;
    setCard(cards[seat.index] ?? null);
  }

  function renderBranch(branch: "left" | "right") {
    const tiers = branchTiers(board.seats, branch);
    const title = branch === "left" ? "Left branch" : "Right branch";
    const guide = tiers[0]?.[0]?.occupant;
    const branchFilled = tiers.flat().filter((s) => s.occupant).length;
    return (
      <section aria-labelledby={`${headingId}-${branch}`} className="rounded-3xl bg-ink/70 px-2 pt-4 pb-5">
        <div className="mb-4 flex flex-wrap items-baseline justify-between gap-x-2 px-3">
          <h3 id={`${headingId}-${branch}`} className="font-display text-base font-semibold tracking-tight">
            {title}
          </h3>
          <p className="text-xs text-muted">
            {guide ? `Led by ${shortName(guide.display_name)}, ` : ""}
            {branchFilled} of 7 filled
          </p>
        </div>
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
    <section aria-labelledby={headingId} className="grid gap-5 lg:gap-6">
      {/* Summary header: the strong element of this page */}
      <div className="gold-card relative overflow-hidden rounded-[1.75rem] p-5 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="flex items-center gap-2 text-sm font-medium text-white/75">
              <span className="live-dot size-2 rounded-full bg-gold" aria-hidden="true" />
              Live
            </p>
            <h2 id={headingId} className="font-display text-2xl font-bold tracking-tight sm:text-3xl">
              {board.group.name}
            </h2>
            <p className="mt-2 inline-flex items-center gap-2 rounded-full bg-white/10 py-1 pr-3 pl-1.5 text-sm font-medium ring-1 ring-white/15">
              <Emblem name={LEVEL_EMBLEM[board.group.level.code] ?? "star"} size={26} />
              {board.group.level.display_name} level
            </p>
          </div>
          <div role="group" aria-label="Board view" className="inline-flex rounded-full bg-white/10 p-1 ring-1 ring-white/15">
            {(["tree", "list"] as const).map((v) => (
              <button
                key={v}
                type="button"
                aria-pressed={view === v}
                onClick={() => setView(v)}
                className={`inline-flex min-h-11 items-center gap-2 rounded-full px-4 text-sm font-semibold ${view === v ? "bg-white text-on-gold" : "text-white hover:bg-white/10"}`}
              >
                {v === "tree" ? <GridIcon size={16} /> : <ListIcon size={16} />}
                {v === "tree" ? "Board" : "List"}
              </button>
            ))}
          </div>
        </div>
        <div className="mt-5">
          <div className="flex items-baseline justify-between text-sm">
            <p className="font-medium">
              <NumberFlow value={board.seats.filter((s) => s.status === "confirmed").length} /> confirmed, {filled} of 15 filled
            </p>
            <p className="text-white/75">{15 - filled} open</p>
          </div>
          <div aria-hidden="true" className="mt-2 grid grid-cols-[repeat(15,minmax(0,1fr))] gap-1">
            {board.seats.map((s) => (
              <span
                key={s.index}
                className={`h-2 rounded-full transition-colors duration-700 ${s.status === "confirmed" ? "bg-gold" : s.occupant ? "bg-gold/45" : "bg-white/15"}`}
              />
            ))}
          </div>
        </div>
      </div>

      {/* The board itself */}
      <div className={`min-w-0 p-3 sm:p-5 lg:p-8 ${PANEL}`}>
        <div role="status" className={announcement ? "toast-in mx-auto mb-3 flex w-fit items-center gap-3 rounded-full bg-navy py-1.5 pr-5 pl-2 text-sm font-medium text-white" : "sr-only"}>
          {announcement ? <LottiePlayer name="medal" className="size-10 shrink-0" /> : null}
          {announcement ?? ""}
        </div>
        {view === "tree" ? (
          <div ref={scroller} className="-mx-3 overflow-x-auto px-3 pb-2 sm:mx-0 sm:px-0" tabIndex={0} role="region" aria-label="Board, scrolls sideways on small screens">
          <p className="mb-2 text-center text-xs text-muted md:hidden">Swipe sideways to see the whole board</p>
          <div className="@container min-w-[41rem]">
            <div className="flex flex-col items-center pt-2">
              <SeatButton seat={legend} mine={legend.index === board.my_seat_index} onOpen={open} />
            </div>
            {/* Legend down to the two Guides, drawn only when the branches sit side by side. */}
            <svg className="mx-auto hidden h-7 w-1/2 @min-[33rem]:block" viewBox="0 0 100 28" preserveAspectRatio="none" aria-hidden="true" focusable="false">
              <path d="M50 0V12M0 28V12H100V28" fill="none" stroke="var(--color-line-strong)" strokeOpacity={0.6} strokeWidth={1.5} strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
            </svg>
            <div className="mt-4 grid gap-3 @min-[33rem]:mt-0 @min-[33rem]:grid-cols-2 @min-[52rem]:gap-5">
              {renderBranch("left")}
              {renderBranch("right")}
            </div>
          </div>
          </div>
        ) : (
          <BoardList board={board} onOpen={open} />
        )}
      </div>

      {/* Side panel: your position, status counts, chat */}
      <aside className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3 lg:items-start">
        {mine ? (
          <section aria-label="Your position" className={`p-5 ${PANEL}`}>
            <h3 className="font-display text-lg font-semibold tracking-tight">Your position</h3>
            <div className="mt-4 flex items-center gap-4">
              <SeatCircle seat={mine} size="lg" />
              <div>
                <p className="font-semibold">{ROLE_LABEL[mine.role]}</p>
                <p className="text-sm text-muted">
                  {mine.branch === "centre" ? "Top of the board" : `${mine.branch === "left" ? "Left" : "Right"} branch, ${mine.position} of ${mine.of}`}
                </p>
              </div>
            </div>
            <dl className="mt-4 grid gap-2 text-sm">
              <div className="flex justify-between gap-3 rounded-2xl bg-ink px-4 py-3">
                <dt className="text-muted">Status</dt>
                <dd className="font-semibold">{STATUS_LABEL[mine.status]}</dd>
              </div>
              {mine.review ? (
                <div className="flex justify-between gap-3 rounded-2xl bg-ink px-4 py-3">
                  <dt className="text-muted">Review</dt>
                  <dd className="font-semibold">{mine.review.type_name}</dd>
                </div>
              ) : null}
            </dl>
          </section>
        ) : null}

        <section aria-label="Positions by status" className={`p-5 ${PANEL}`}>
          <h3 className="font-display text-lg font-semibold tracking-tight">Positions by status</h3>
          <ul className="mt-3 grid gap-1">
            {STATUS_ORDER.map((st) => (
              <li key={st} className="flex items-center gap-3 py-1.5">
                <span aria-hidden="true" className="-my-2 -ml-2 origin-center scale-[0.62]">
                  <SeatCircle seat={sampleSeat(st)} still />
                </span>
                <span className="-ml-2 flex-1">{STATUS_LABEL[st]}</span>
                <NumberFlow value={count(st)} className="font-display text-lg font-semibold tabular-nums" />
              </li>
            ))}
          </ul>
        </section>

        <Link href={chatHref} className={`flex items-center gap-4 p-5 hover:bg-ink sm:col-span-2 lg:col-span-1 ${PANEL}`}>
          <span className="grid size-12 shrink-0 place-items-center rounded-full bg-navy text-gold">
            <ChatIcon size={22} />
          </span>
          <span className="min-w-0 flex-1">
            <span className="block font-semibold">Board chat</span>
            <span className="block text-sm text-muted">Talk with the members of this board</span>
          </span>
          <ChevronRightIcon className="shrink-0 text-muted" />
        </Link>
      </aside>

      <MemberCardDialog
        card={card}
        viewerId={mine?.occupant?.member_id}
        reviewTypes={reviewTypes}
        canOpenReviews={canOpenReviews}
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
    <div className="overflow-x-auto rounded-2xl" tabIndex={0} role="region" aria-label="Positions table">
      <table className="w-full min-w-[34rem] text-left text-sm">
        <caption className="sr-only">All 15 positions on {board.group.name}</caption>
        <thead className="text-xs text-muted">
          <tr>
            <th scope="col" className="px-3 py-2.5 font-semibold">Seat</th>
            <th scope="col" className="px-3 py-2.5 font-semibold">Role</th>
            <th scope="col" className="px-3 py-2.5 font-semibold">Branch</th>
            <th scope="col" className="px-3 py-2.5 font-semibold">Member</th>
            <th scope="col" className="px-3 py-2.5 font-semibold">Status</th>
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
                  <button type="button" onClick={(e) => onOpen(s, e.currentTarget)} className="min-h-11 text-left font-semibold text-accent underline-offset-4 hover:underline">
                    {s.occupant.display_name}
                    {s.index === board.my_seat_index ? <span className="font-normal text-muted"> (you)</span> : null}
                  </button>
                ) : (
                  <span className="text-muted">Open position</span>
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
