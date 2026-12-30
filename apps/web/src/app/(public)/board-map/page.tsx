import type { Metadata } from "next";
import Link from "next/link";
import { Logo } from "@/components/brand/Logo";
import { getOptionalMember } from "@/lib/api/server";

export const metadata: Metadata = { title: "Board split map" };

const ROLE_STYLE: Record<string, string> = {
  Legend: "bg-navy text-white ring-navy",
  Guide: "bg-gold text-on-gold ring-gold",
  Builder: "bg-panel text-fg ring-line-strong",
  Spark: "bg-panel-raised text-muted ring-line",
};

/** One numbered seat. */
function MapSeat({ n, role }: { n: number; role: keyof typeof ROLE_STYLE }) {
  return (
    <li className="flex flex-col items-center gap-1">
      <span
        className={`flex size-11 items-center justify-center rounded-full text-base font-bold ring-2 ${ROLE_STYLE[role]}`}
      >
        {n}
      </span>
      <span className="text-[9px] uppercase tracking-wide text-muted">{role}</span>
    </li>
  );
}

/** A tier column: seats stacked vertically, like the real board. */
function Column({ seats, role }: { seats: number[]; role: keyof typeof ROLE_STYLE }) {
  return (
    <ul className="grid justify-items-center gap-y-3">
      {seats.map((n) => (
        <MapSeat key={n} n={n} role={role} />
      ))}
    </ul>
  );
}

const RULES: { from: string; to: string }[] = [
  {
    from: "Either side (7 seats full)",
    to: "splits into its own board at the next level as soon as its 4 Sparks are confirmed — it does not wait for the other side",
  },
  { from: "Guide (seat 2 or 3)", to: "becomes the NEW Legend — seat 1 on that side's new board" },
  { from: "Builders (4–5 or 6–7)", to: "become the NEW Guides — seats 2–3 on the new board" },
  { from: "Sparks (8–11 or 12–15)", to: "become the NEW Builders — seats 4–7 on the new board" },
  {
    from: "Seat 1 (Legend)",
    to: "unlocks the next level once 4 Sparks have gifted them (compulsory join & gift while staying active on the previous board); automatically leaves the old board once all 8 Sparks complete",
  },
  { from: "Spark seats 8–15", to: "start open on each new board" },
];

export default async function BoardMapPage() {
  const me = await getOptionalMember();
  return (
    <main className="mx-auto max-w-3xl px-4 py-8">
      <header className="mb-8 flex items-center justify-between gap-3">
        <Link href={me ? "/home" : "/"} className="w-fit">
          <Logo size={34} />
        </Link>
        <Link
          href={me ? "/home" : "/sign-in"}
          className="inline-flex min-h-11 items-center rounded-full bg-navy px-5 text-sm font-semibold text-white hover:bg-navy-2"
        >
          {me ? "Dashboard" : "Sign in"}
        </Link>
      </header>
      <h1 className="text-2xl font-bold text-fg">Board split map</h1>
      <p className="mt-1 text-sm text-muted">
        The same layout as the live board, landscape, with every seat number. Legend in the
        middle, each branch spreading outward: Guide, Builders, Sparks.
      </p>

      <section
        aria-label="The 15 seats"
        className="mt-8 overflow-x-auto rounded-2xl border border-line bg-surface p-4 sm:p-6"
      >
        <p className="mb-3 text-center text-xs font-medium text-accent sm:hidden">
          Swipe sideways to see all 15 seats →
        </p>
        <div className="grid min-w-[560px] grid-cols-[1fr_1fr_1fr_auto_1fr_1fr_1fr] items-center gap-x-2">
          {/* Left branch, outermost first (as on the live board) */}
          <Column seats={[8, 9, 10, 11]} role="Spark" />
          <Column seats={[4, 5]} role="Builder" />
          <Column seats={[2]} role="Guide" />
          {/* Legend in the centre */}
          <div className="px-3">
            <MapSeat n={1} role="Legend" />
          </div>
          {/* Right branch, Legend outward */}
          <Column seats={[3]} role="Guide" />
          <Column seats={[6, 7]} role="Builder" />
          <Column seats={[12, 13, 14, 15]} role="Spark" />
        </div>
        <p className="mt-4 text-center text-xs text-muted">
          ← Left branch: Sparks 8–11, Builders 4–5, Guide 2 · Legend 1 · Right branch: Guide 3,
          Builders 6–7, Sparks 12–15 →
        </p>
      </section>

      <section aria-label="Split rule" className="mt-6">
        <h2 className="text-lg font-semibold text-fg">Current split rule</h2>
        <ul className="mt-3 space-y-2">
          {RULES.map((r) => (
            <li
              key={r.from}
              className="flex flex-col gap-0.5 rounded-xl border border-line/70 bg-surface/60 px-3.5 py-3 text-sm sm:flex-row sm:items-baseline sm:gap-2 sm:rounded-none sm:border-0 sm:bg-transparent sm:p-0"
            >
              <span className="font-semibold text-navy">{r.from}</span>
              <span aria-hidden className="hidden sm:inline">→</span>
              <span className="text-muted">{r.to}</span>
            </li>
          ))}
        </ul>
      </section>
    </main>
  );
}
