"use client";

import { useState } from "react";
import type { SeatView } from "@/lib/api/types";
import { ROLE_LABEL, STATUS_LABEL, shortName } from "@/lib/board";
import { SeatCircle } from "./SeatCircle";

/** Extra words for screen readers, after the visible initials, role and name. */
export function seatDetails(seat: SeatView, mine: boolean): string {
  const where = seat.branch === "centre" ? "top of the board" : `${seat.branch} branch, ${seat.position} of ${seat.of}`;
  const status = seat.review
    ? `${seat.review.type_name}: ${STATUS_LABEL[seat.status].toLowerCase()}`
    : STATUS_LABEL[seat.status];
  return `, ${where}, ${status}${mine ? ", you" : ""}`;
}

export function SeatButton({
  seat,
  mine,
  onOpen,
}: {
  seat: SeatView;
  mine: boolean;
  onOpen: (s: SeatView, el: HTMLButtonElement) => void;
}) {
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
