"use client";

import NumberFlow from "@number-flow/react";
import Link from "next/link";
import { useId, useRef, useState } from "react";
import type { components } from "@/lib/api/schema";
import type { BoardView, MemberCard, SeatStatus, SeatView } from "@/lib/api/types";

type ReviewTypeOut = components["schemas"]["ReviewType"];
type Gift = components["schemas"]["GiftOut"];
import { ROLE_LABEL, STATUS_LABEL, branchTiers, legendSeat, shortName } from "@/lib/board";
import { SeatCircle } from "./SeatCircle";
import { SeatButton } from "./SeatButton";
import { ShareBoardLink } from "./ShareBoardLink";
import { MemberCardDialog } from "@/components/member-card/MemberCardDialog";
import { ChatIcon, ChevronRightIcon, GridIcon, ListIcon } from "@/components/ui/icons";
import { Emblem, LEVEL_EMBLEM } from "@/components/brand/Emblem";
import { LottiePlayer } from "@/components/ui/LottiePlayer";

type Props = {
  board: BoardView;
  /** Member cards the viewer may open, keyed by seat index. */
  cards: Partial<Record<number, MemberCard>>;
  /** Gifts on this board, used to show the Spark's Gifted button in their seat card. */
  gifts?: Gift[];
  chatHref: string;
  /** Latest live update, announced politely to screen readers and shown above the board. */
  announcement?: string | null;
  reviewTypes?: ReviewTypeOut[];
  canOpenReviews?: boolean;
};

const STATUS_ORDER: SeatStatus[] = ["confirmed", "pending", "declined", "open"];
const PANEL = "border-t border-line";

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

export function Board({ board, cards, gifts = [], chatHref, announcement = null, reviewTypes = [], canOpenReviews = false }: Props) {
  const [view, setView] = useState<"tree" | "list">("tree");
  const [card, setCard] = useState<MemberCard | null>(null);
  const [cardSeat, setCardSeat] = useState<number | null>(null);
  const opener = useRef<HTMLButtonElement | null>(null);
  const headingId = useId();
  const legend = legendSeat(board.seats);
  const filled = board.seats.filter((s) => s.occupant).length;
  const mine = board.seats.find((s) => s.index === board.my_seat_index) ?? null;
  const myGift = mine?.occupant
    ? (gifts.find((g) => g.giver.member_id === mine.occupant?.member_id && g.status !== "resolved") ?? null)
    : null;
  const iAmLegend = board.my_seat_index === 1;
  const count = (st: SeatStatus) => board.seats.filter((s) => s.status === st).length;

  function open(seat: SeatView, el: HTMLButtonElement) {
    opener.current = el;
    setCardSeat(seat.index);
    setCard(cards[seat.index] ?? null);
  }

  /** One half of the wheel: Guide nearest the Legend, Builders next, Sparks outermost. */
  function renderHalf(branch: "left" | "right") {
    const tiers = branchTiers(board.seats, branch);
    const guide = tiers[0]?.[0]?.occupant;
    const branchFilled = tiers.flat().filter((s) => s.occupant).length;
    // The left half reads outermost -> Legend; the right half mirrors it.
    const columns = branch === "left" ? [...tiers].reverse() : tiers;
    return (
      <section aria-labelledby={`${headingId}-${branch}`} className="min-w-0 flex-1">
        <h3 id={`${headingId}-${branch}`} className="sr-only">
          {branch === "left" ? "Left branch" : "Right branch"}
        </h3>
        <p className="mb-1 text-center text-[11px] text-muted">
          {guide ? `Led by ${shortName(guide.display_name)} · ` : ""}
          {branchFilled} of 7
        </p>
        <div className="grid grid-cols-3 items-center gap-x-1">
          {columns.map((tier, t) => (
            <ul key={t} aria-label={`${ROLE_LABEL[tier[0]?.role ?? "spark"]}s`} className="grid justify-items-center gap-y-2 py-1">
              {tier.map((s) => (
                <li key={s.index} className="flex w-full justify-center">
                  <SeatButton seat={s} mine={s.index === board.my_seat_index} onOpen={open} />
                </li>
              ))}
            </ul>
          ))}
        </div>
      </section>
    );
  }

  return (
    <section
      aria-labelledby={headingId}
      data-level={board.group.level.code}
      className="grid gap-5 lg:gap-6"
    >
      {/* Summary header */}
      <div className="board-chrome relative">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="flex items-center gap-2 text-sm font-medium text-muted">
              <span className="live-dot size-2 rounded-full bg-gold" aria-hidden="true" />
              Live
            </p>
            <h2 id={headingId} className="font-display text-2xl font-bold tracking-tight sm:text-3xl">
              {board.group.name}
            </h2>
            <p className="board-level-pill mt-2 inline-flex items-center gap-2 rounded-full border py-1 pr-3 pl-1.5 text-sm font-semibold">
              <Emblem name={LEVEL_EMBLEM[board.group.level.code] ?? "star"} size={26} />
              {board.group.level.display_name} level
            </p>
          </div>
          <div role="group" aria-label="Board view" className="inline-flex rounded-full p-1 ring-1 ring-line">
            {(["tree", "list"] as const).map((v) => (
              <button
                key={v}
                type="button"
                aria-pressed={view === v}
                onClick={() => setView(v)}
                className={`inline-flex min-h-11 items-center gap-2 rounded-full px-4 text-sm font-semibold ${view === v ? "bg-navy text-white" : "text-muted hover:text-fg"}`}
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
            <p className="text-muted">{15 - filled} open</p>
          </div>
          <div aria-hidden="true" className="mt-2 grid grid-cols-[repeat(15,minmax(0,1fr))] gap-1">
            {board.seats.map((s) => (
              <span
                key={s.index}
                className={`h-2 rounded-full transition-colors duration-700 ${s.status === "confirmed" ? "bg-gold" : s.occupant ? "bg-gold/45" : "bg-line"}`}
              />
            ))}
          </div>
        </div>
      </div>

      {/* The wheel: Legend in the middle, one branch on each side. Always landscape;
          on a portrait phone the stage is turned sideways by CSS (.board-stage). */}
      {board.system_recipient ? (
        <div
          role="note"
          className="board-chrome rounded-2xl border border-gold/60 bg-gold/10 px-4 py-3 text-sm leading-relaxed text-fg"
        >
          {board.my_seat_index === 1 ? (
            <>
              <strong className="font-semibold">Level 3 first gift:</strong> The 1st Spark gift on
              this board goes to <span className="font-semibold">{board.system_recipient.collector.display_name}</span>.
              Once RISE 20 confirms it, the system disappears and the remaining 7 gifts come
              directly to you (your 4-gift SUMMIT unlock countdown starts after that).
            </>
          ) : board.system_recipient.status === "open" ||
            board.system_recipient.giver_member_id === mine?.occupant?.member_id ? (
            <>
              <strong className="font-semibold">Level 3 first gift:</strong> Tap Seat 1 (
              <span className="font-semibold">{board.system_recipient.collector.display_name}</span>
              ) to view contact details and send the 1st gift. Once RISE 20 confirms it, the board
              switches to the Legend for the remaining 7 gifts.
            </>
          ) : (
            <>
              <strong className="font-semibold">Level 3 first gift</strong> is being handled with{" "}
              <span className="font-semibold">{board.system_recipient.collector.display_name}</span>.
              Your gift goes directly to the Legend on Seat 1.
            </>
          )}
        </div>
      ) : null}
      <div className="board-stage board-level-surface min-w-0 rounded-2xl border p-4 sm:p-6">
        <div role="status" className={announcement ? "toast-in mx-auto mb-3 flex w-fit items-center gap-3 rounded-full bg-navy py-1.5 pr-5 pl-2 text-sm font-medium text-white" : "sr-only"}>
          {announcement ? <LottiePlayer name="medal" className="size-10 shrink-0" /> : null}
          {announcement ?? ""}
        </div>
        {view === "tree" ? (
          <div className="min-h-0 flex-1 overflow-auto pb-2" role="region" aria-label="Board wheel" tabIndex={0}>
            <div className="portrait-flex mb-1 items-center justify-between px-1">
              <Link href="/home" className="inline-flex min-h-11 items-center gap-1.5 rounded-full px-3 text-sm font-semibold text-muted hover:text-fg">
                <ChevronRightIcon size={16} className="rotate-180" /> Back
              </Link>
              <ShareBoardLink groupId={board.group.id} />
            </div>
            <p className="portrait-only mb-2 text-center text-xs text-muted">The board is sideways — tap Back to return</p>
            <div className="board-wheel flex items-center gap-2 py-2 pt-7">
              {renderHalf("left")}
              <div className="flex shrink-0 flex-col items-center px-1">
                <SeatButton seat={legend} mine={legend.index === board.my_seat_index} onOpen={open} />
              </div>
              {renderHalf("right")}
            </div>
          </div>
        ) : (
          <BoardList board={board} onOpen={open} />
        )}
      </div>

      {/* Side panel: your position, status counts, chat */}
      <aside className="board-chrome grid gap-5 sm:grid-cols-2 lg:grid-cols-3 lg:items-start">
        {mine ? (
          <section aria-label="Your position" className={`pt-5 ${PANEL}`}>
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
              <div className="flex justify-between gap-3 border-b border-line py-3">
                <dt className="text-muted">Status</dt>
                <dd className="font-semibold">{STATUS_LABEL[mine.status]}</dd>
              </div>
              {mine.review ? (
                <div className="flex justify-between gap-3 border-b border-line py-3">
                  <dt className="text-muted">Review</dt>
                  <dd className="font-semibold">{mine.review.type_name}</dd>
                </div>
              ) : null}
            </dl>
          </section>
        ) : null}

        <section aria-label="Positions by status" className={`pt-5 ${PANEL}`}>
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

        <Link href={chatHref} className={`flex items-center gap-4 pt-5 hover:text-accent sm:col-span-2 lg:col-span-1 ${PANEL}`}>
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
        canConfirmSeat={iAmLegend}
        groupId={board.group.id}
        seatIndex={cardSeat}
        myGift={myGift}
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
