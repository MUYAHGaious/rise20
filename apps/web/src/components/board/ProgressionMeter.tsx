import type { SeatView } from "@/lib/api/types";
import { ROLE_LABEL } from "@/lib/board";

/** The gifting stages in order; a seat counts toward its stage when confirmed. */
const STAGES = ["spark", "builder", "guide", "legend"] as const;
const STAGE_TOTAL: Record<(typeof STAGES)[number], number> = { spark: 8, builder: 4, guide: 2, legend: 1 };

/**
 * How far this board has progressed: confirmed members per stage.
 * Either side splits as soon as its 4 Sparks are confirmed (PRD §10).
 */
export function ProgressionMeter({ seats }: { seats: readonly SeatView[] }) {
  const counts = Object.fromEntries(
    STAGES.map((stage) => [
      stage,
      seats.filter((s) => s.role === stage && s.status === "confirmed").length,
    ]),
  ) as Record<(typeof STAGES)[number], number>;
  const leftSparksDone =
    seats.filter((s) => s.role === "spark" && s.branch === "left" && s.status === "confirmed").length === 4;
  const rightSparksDone =
    seats.filter((s) => s.role === "spark" && s.branch === "right" && s.status === "confirmed").length === 4;
  const readinessMessage =
    leftSparksDone && rightSparksDone
      ? "Every Spark is confirmed — this board is ready to split into two at the next level."
      : leftSparksDone
        ? "Left side Sparks are confirmed — the left side is ready to split without waiting for the right."
        : rightSparksDone
          ? "Right side Sparks are confirmed — the right side is ready to split without waiting for the left."
          : null;
  return (
    <section aria-label="Board progression" className="mt-6">
      <h3 className="font-display text-lg font-semibold tracking-tight">Progression</h3>
      <ol className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[...STAGES].reverse().map((stage) => {
          const done = counts[stage];
          const total = STAGE_TOTAL[stage];
          const complete = done === total;
          return (
            <li
              key={stage}
              className={`rounded-2xl p-4 ring-1 ${complete ? "bg-gold/15 ring-gold" : "ring-line"}`}
            >
              <p className="text-sm font-medium text-muted">{ROLE_LABEL[stage]}s</p>
              <p className="mt-1 font-display text-2xl font-bold tabular-nums">
                {done}
                <span className="text-base font-medium text-muted">/{total}</span>
              </p>
              <div aria-hidden="true" className="mt-2 grid grid-cols-[repeat(var(--n),minmax(0,1fr))] gap-0.5" style={{ ["--n" as string]: total }}>
                {Array.from({ length: total }, (_, i) => (
                  <span key={i} className={`h-1.5 rounded-full ${i < done ? "bg-gold" : "bg-line"}`} />
                ))}
              </div>
            </li>
          );
        })}
      </ol>
      {readinessMessage ? (
        <p className="mt-3 rounded-full bg-gold/15 px-4 py-2 text-sm font-medium text-fg ring-1 ring-gold">
          {readinessMessage}
        </p>
      ) : null}
    </section>
  );
}
