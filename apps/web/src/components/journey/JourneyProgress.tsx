import type { Journey } from "@/lib/api/types";
import { CheckIcon } from "@/components/ui/icons";

const STATE_TEXT = { completed: "completed", current: "current level", upcoming: "upcoming" } as const;

/** The five levels in order with the current one marked (PRD §9). */
export function JourneyProgress({ journey }: { journey: Journey }) {
  return (
    <ol className="grid grid-cols-5 gap-1" aria-label="Member journey">
      {journey.levels.map((level, i) => {
        const current = level.state === "current";
        const done = level.state === "completed";
        return (
          <li key={level.code} aria-current={current ? "step" : undefined} className="relative flex flex-col items-center text-center">
            {i > 0 ? (
              <span aria-hidden="true" className={`absolute top-4 right-1/2 h-0.5 w-full ${done || current ? "bg-gold" : "bg-line"}`} />
            ) : null}
            <span
              className={`relative grid size-8 place-items-center rounded-full text-xs font-bold ${
                current
                  ? "bg-gold text-navy ring-4 ring-gold/25"
                  : done
                    ? "bg-gold/85 text-navy"
                    : "border-2 border-line-strong bg-ink text-muted"
              }`}
              aria-hidden="true"
            >
              {done ? <CheckIcon size={14} /> : i + 1}
            </span>
            <span className={`mt-2 text-[10px] font-semibold tracking-wider sm:text-xs ${current ? "text-accent" : "text-muted"}`}>
              {level.display_name}
            </span>
            <span className="sr-only">, {STATE_TEXT[level.state]}</span>
          </li>
        );
      })}
    </ol>
  );
}
