import type { Branch, Role, SeatStatus, SeatView } from "@/lib/api/types";

export const ROLE_LABEL: Record<Role, string> = {
  legend: "Legend",
  guide: "Guide",
  builder: "Builder",
  spark: "Spark",
};

export const ROLE_LETTER: Record<Role, string> = {
  legend: "L",
  guide: "G",
  builder: "B",
  spark: "S",
};

export const BRANCH_LABEL: Record<Branch, string> = {
  centre: "Top",
  left: "Left branch",
  right: "Right branch",
};

export const STATUS_LABEL: Record<SeatStatus, string> = {
  open: "Open position",
  pending: "Pending",
  confirmed: "Confirmed",
  declined: "Declined",
};

/** Seats of one branch, grouped by tier (Guide, Builders, Sparks), in display order. */
export function branchTiers(seats: readonly SeatView[], branch: "left" | "right"): SeatView[][] {
  const tiers: SeatView[][] = [[], [], []];
  for (const seat of seats) {
    if (seat.branch === branch) tiers[seat.tier - 1]?.push(seat);
  }
  for (const tier of tiers) tier.sort((a, b) => a.position - b.position);
  return tiers;
}

export function legendSeat(seats: readonly SeatView[]): SeatView {
  const legend = seats.find((s) => s.index === 1);
  if (!legend) throw new Error("A board always has seat 1");
  return legend;
}

/** Short visible name under a seat, e.g. "Marie D.". */
export function shortName(displayName: string): string {
  const parts = displayName.trim().split(/\s+/);
  if (parts.length === 1) return parts[0] ?? displayName;
  const last = parts[parts.length - 1] ?? "";
  return `${parts[0]} ${Array.from(last)[0] ?? ""}.`;
}
