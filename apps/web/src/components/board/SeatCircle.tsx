"use client";

import { motion } from "motion/react";
import type { SeatView } from "@/lib/api/types";
import { ROLE_LETTER } from "@/lib/board";
import { AvatarImage } from "@/components/ui/AvatarImage";
import { CheckIcon, ClockIcon, CrownIcon, CrossIcon } from "@/components/ui/icons";

/**
 * The circle for one seat. Status is shown by ring style and a badge icon as
 * well as colour (PRD §6: never colour alone):
 *   confirmed: navy fill, solid gold ring, check
 *   pending:   dashed amber ring, clock, soft pulse
 *   declined:  solid red ring, cross
 *   open:      dotted grey ring, role letter only
 *
 * `fresh` marks a seat whose status changed while the page was open: a gold
 * ring draws around it and a second ring bursts outward.
 */
const RING: Record<SeatView["status"], string> = {
  confirmed: "bg-navy border-[3px] border-solid border-gold text-gold-soft",
  pending: "bg-panel border-[3px] border-dashed border-pending text-fg",
  declined: "bg-panel border-[3px] border-solid border-declined text-fg",
  open: "bg-transparent border-2 border-dotted border-open text-muted",
};

const BADGE: Record<Exclude<SeatView["status"], "open">, { className: string; icon: React.ReactNode }> = {
  confirmed: { className: "bg-gold text-on-gold", icon: <CheckIcon size={12} /> },
  pending: { className: "bg-pending text-white", icon: <ClockIcon size={12} /> },
  declined: { className: "bg-declined text-white", icon: <CrossIcon size={12} /> },
};

export function SeatCircle({
  seat,
  size = "md",
  still = false,
  fresh = false,
}: {
  seat: SeatView;
  size?: "md" | "lg";
  still?: boolean;
  fresh?: boolean;
}) {
  const dims = size === "lg" ? "size-16 text-xl" : "size-14 text-lg";
  const badge = seat.status === "open" ? null : BADGE[seat.status];
  const celebrate = fresh && seat.status === "confirmed";
  // The Legend stands apart: a crown above the circle and a second gold ring.
  const isLegend = seat.role === "legend";
  return (
    <span className={`relative grid shrink-0 place-items-center rounded-full font-semibold ${still ? "" : "seat-pop"} ${dims} ${RING[seat.status]} ${isLegend ? "shadow-[0_0_0_3px_var(--page),0_0_0_5px_var(--color-gold)]" : ""}`}>
      {isLegend ? (
        <span aria-hidden="true" className="absolute -top-4 grid place-items-center rounded-full bg-[var(--page)] px-1 leading-none text-gold">
          <CrownIcon size={18} />
        </span>
      ) : null}
      {seat.status === "pending" && !still ? (
        <span aria-hidden="true" className="seat-ping pointer-events-none absolute -inset-[3px] rounded-full border-2 border-pending" />
      ) : null}
      {celebrate ? (
        <>
          <motion.span
            aria-hidden="true"
            className="pointer-events-none absolute -inset-[3px] rounded-full border-2 border-gold"
            initial={{ scale: 1, opacity: 0.9 }}
            animate={{ scale: 1.9, opacity: 0 }}
            transition={{ duration: 0.9, ease: "easeOut" }}
          />
          <svg aria-hidden="true" focusable="false" viewBox="0 0 64 64" className="pointer-events-none absolute -inset-[7px] -rotate-90">
            <motion.circle
              cx="32"
              cy="32"
              r="30"
              fill="none"
              stroke="#f3dca8"
              strokeWidth="2.500"
              strokeLinecap="round"
              initial={{ pathLength: 0, opacity: 1 }}
              animate={{ pathLength: 1, opacity: [1, 1, 0] }}
              transition={{ duration: 1.300, ease: "easeInOut", times: [0, 0.750, 1] }}
            />
          </svg>
        </>
      ) : null}
      <span className="grid size-full place-items-center overflow-hidden rounded-full">
        {seat.occupant ? (
          <AvatarImage
            src={seat.occupant.avatar_url}
            initials={seat.occupant.initials}
            className="leading-none tracking-wide"
          />
        ) : (
          <span className="leading-none tracking-wide">{ROLE_LETTER[seat.role]}</span>
        )}
      </span>
      {badge ? (
        <motion.span
          className={`absolute -right-0.5 -bottom-0.5 grid size-5 place-items-center rounded-full ring-2 ring-surface ${badge.className}`}
          initial={celebrate ? { scale: 0, rotate: -90 } : false}
          animate={{ scale: 1, rotate: 0 }}
          transition={{ type: "spring", stiffness: 500, damping: 18, delay: 0.350 }}
        >
          {badge.icon}
        </motion.span>
      ) : null}
    </span>
  );
}
