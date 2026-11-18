import type { Journey } from "@/lib/api/types";
import { CheckIcon } from "@/components/ui/icons";
import { Icon3D, LEVEL_ICON } from "@/components/ui/Icon3D";

const STATE_TEXT = { completed: "completed", current: "current level", upcoming: "upcoming" } as const;

/** The five levels in order with the current one marked (PRD §9). */
export function JourneyProgress({ journey }: { journey: Journey }) {
  return (
    <ol className="grid grid-cols-5 gap-1" aria-label="Member journey">
      {journey.levels.map((level, i) => {
        const current = level.state === "current";
        const done = level.state === "completed";
        const icon = LEVEL_ICON[level.code];
        return (
          <li key={level.code} aria-current={current ? "step" : undefined} className="relative flex flex-col items-center text-center">
            {i > 0 ? (
              <span aria-hidden="true" className={`absolute top-6 right-1/2 h-0.5 w-full ${done || current ? "bg-gold" : "bg-line"}`} />
            ) : null}
            <span
              aria-hidden="true"
              className={`relative z-10 grid size-12 place-items-center rounded-full ${
                current ? "bg-navy shadow-[0_8px_18px_-8px_rgb(16_27_48/0.7)] ring-[3px] ring-gold" : done ? "bg-gold/25 ring-2 ring-gold" : "bg-ink ring-1 ring-line"
              }`}
            >
              {icon ? <Icon3D name={icon} size={current ? 30 : 26} className={current || done ? "" : "opacity-45 grayscale"} /> : i + 1}
              {done ? (
                <span className="absolute -right-0.5 -bottom-0.5 grid size-4 place-items-center rounded-full bg-gold text-navy ring-2 ring-white">
                  <CheckIcon size={10} />
                </span>
              ) : null}
            </span>
            <span className={`mt-2 text-[10px] font-semibold tracking-wide sm:text-xs ${current ? "text-fg" : "text-muted"}`}>
              {level.display_name}
            </span>
            <span className="sr-only">, {STATE_TEXT[level.state]}</span>
          </li>
        );
      })}
    </ol>
  );
}
