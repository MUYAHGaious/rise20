import type { SeatView } from "@/lib/api/types";
import { ROLE_LETTER } from "@/lib/board";
import { CheckIcon, ClockIcon, CrossIcon } from "@/components/ui/icons";

/**
 * The circle for one seat. Status is shown by ring style and a badge icon as
 * well as colour (PRD §6: never colour alone):
 *   confirmed: dark fill, solid gold ring, check
 *   pending:   dashed amber ring, clock
 *   declined:  solid red ring, cross
 *   open:      dotted grey ring, role letter only
 */
const RING: Record<SeatView["status"], string> = {
  confirmed: "bg-navy border-[3px] border-solid border-gold text-gold-soft",
  pending: "bg-panel border-[3px] border-dashed border-pending text-fg",
  declined: "bg-panel border-[3px] border-solid border-declined text-fg",
  open: "bg-transparent border-2 border-dotted border-open text-open",
};

const BADGE: Record<Exclude<SeatView["status"], "open">, { className: string; icon: React.ReactNode }> = {
  confirmed: { className: "bg-gold text-navy", icon: <CheckIcon size={12} /> },
  pending: { className: "bg-pending text-white", icon: <ClockIcon size={12} /> },
  declined: { className: "bg-declined text-white", icon: <CrossIcon size={12} /> },
};

export function SeatCircle({ seat, size = "md" }: { seat: SeatView; size?: "md" | "lg" }) {
  const dims = size === "lg" ? "size-16 text-xl" : "size-14 text-lg";
  const badge = seat.status === "open" ? null : BADGE[seat.status];
  return (
    <span className={`relative grid shrink-0 place-items-center rounded-full font-semibold ${dims} ${RING[seat.status]}`}>
      <span className="leading-none tracking-wide">{seat.occupant?.initials ?? ROLE_LETTER[seat.role]}</span>
      {badge ? (
        <span
          className={`absolute -right-0.5 -bottom-0.5 grid size-5 place-items-center rounded-full ring-2 ring-white ${badge.className}`}
        >
          {badge.icon}
        </span>
      ) : null}
    </span>
  );
}
