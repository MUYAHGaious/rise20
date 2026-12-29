import Link from "next/link";
import type { components } from "@/lib/api/schema";
import { ROLE_LABEL } from "@/lib/board";

type MyBoard = components["schemas"]["MyBoardSummary"];

/**
 * Lets a member who sits on multiple active boards (e.g. still Legend on
 * GENESIS while joining IGNITE as a Spark) switch between them cleanly.
 */
export function BoardSwitcher({
  boards,
  activeGroupId,
}: {
  boards: MyBoard[];
  activeGroupId: string;
}) {
  if (boards.length <= 1) return null;
  const idx = boards.findIndex((b) => b.group.id === activeGroupId);
  const prev = idx > 0 ? boards[idx - 1] : null;
  const next = idx >= 0 && idx < boards.length - 1 ? boards[idx + 1] : null;

  return (
    <nav
      aria-label="Your active boards"
      className="portrait-hidden mb-4 grid gap-2 border-b border-line pb-3"
    >
      <div className="flex flex-wrap items-center gap-2">
        {boards.map((b) => {
          const active = b.group.id === activeGroupId;
          return (
            <Link
              key={b.group.id}
              data-level={b.group.level.code}
              href={`/board?group=${b.group.id}`}
              aria-current={active ? "page" : undefined}
              className={`inline-flex min-h-11 items-center gap-2 rounded-full px-4 py-1.5 text-sm font-semibold transition-colors ${
                active
                  ? "bg-navy text-gold ring-2 ring-gold"
                  : "board-level-surface border text-fg hover:ring-1 hover:ring-line-strong"
              }`}
            >
              <span
                className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide ${
                  active ? "bg-gold/20 text-gold" : "board-level-pill border"
                }`}
              >
                {b.group.level.display_name}
              </span>
              <span className="truncate">{b.group.name}</span>
              <span className={active ? "text-xs text-gold-soft" : "text-xs text-muted"}>
                · {ROLE_LABEL[b.role]}
              </span>
            </Link>
          );
        })}
      </div>
      {prev || next ? (
        <div className="flex items-center justify-between text-xs font-medium text-muted">
          {prev ? (
            <Link
              href={`/board?group=${prev.group.id}`}
              className="hover:text-accent underline-offset-4 hover:underline"
            >
              ← Previous board ({prev.group.level.display_name})
            </Link>
          ) : (
            <span />
          )}
          {next ? (
            <Link
              href={`/board?group=${next.group.id}`}
              className="hover:text-accent underline-offset-4 hover:underline"
            >
              Next board ({next.group.level.display_name}) →
            </Link>
          ) : null}
        </div>
      ) : null}
    </nav>
  );
}
