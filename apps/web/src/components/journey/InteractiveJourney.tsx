"use client";

import Link from "next/link";
import { useState } from "react";
import { BoardUpgradeOfferModal } from "@/components/board/BoardUpgradeOfferModal";
import { Emblem, LEVEL_EMBLEM } from "@/components/brand/Emblem";
import { CheckIcon } from "@/components/ui/icons";
import type { components } from "@/lib/api/schema";
import type { Journey } from "@/lib/api/types";

type MyBoard = components["schemas"]["MyBoardSummary"];
type BoardUpgradeOffer = components["schemas"]["BoardUpgradeOfferOut"];

const STATE_TEXT = { completed: "completed", current: "current level", upcoming: "upcoming" } as const;

/**
 * Interactive five-level strip on the Home page:
 * - Active board at a level: click opens that board directly.
 * - Unlocked eligible next level: click opens the join confirmation popup.
 * - Other levels: click shows a clear inline eligibility message.
 */
export function InteractiveJourney({
  journey,
  boards,
  pendingOffer,
}: {
  journey: Journey;
  boards: MyBoard[];
  pendingOffer: BoardUpgradeOffer | null;
}) {
  const [showOffer, setShowOffer] = useState(false);
  const [infoText, setInfoText] = useState<string | null>(null);

  return (
    <div className="grid gap-3">
      <ol className="grid grid-cols-5 gap-1" aria-label="Member journey">
        {journey.levels.map((level, i) => {
          const current = level.state === "current";
          const done = level.state === "completed";
          const emblem = LEVEL_EMBLEM[level.code];
          const activeBoard = boards.find((b) => b.group.level.code === level.code);
          const isUnlocked =
            !activeBoard && pendingOffer !== null && pendingOffer.target_board.level.code === level.code;
          const prevLevelName = i > 0 ? journey.levels[i - 1].display_name : null;

          const inner = (
            <>
              <span
                aria-hidden="true"
                data-level={level.code}
                className={`relative z-10 grid size-12 place-items-center rounded-full border-2 ${
                  activeBoard || isUnlocked || current || done
                    ? "board-level-surface"
                    : "border-line bg-surface"
                } ${current ? "emblem-glow" : ""} ${isUnlocked ? "ring-2 ring-gold ring-offset-2 ring-offset-panel" : ""}`}
              >
                {emblem ? (
                  <Emblem name={emblem} size={current || isUnlocked ? 44 : 38} dim={!activeBoard && !isUnlocked && !current && !done} />
                ) : (
                  i + 1
                )}
                {done ? (
                  <span className="absolute -right-0.5 -bottom-0.5 grid size-4 place-items-center rounded-full bg-gold text-on-gold ring-2 ring-surface">
                    <CheckIcon size={10} />
                  </span>
                ) : null}
              </span>
              <span
                className={`mt-2 text-[10px] font-semibold tracking-wide sm:text-xs ${
                  current || activeBoard || isUnlocked ? "text-fg" : "text-muted"
                }`}
              >
                {level.display_name}
              </span>
              {isUnlocked ? (
                <span className="mt-0.5 rounded-full bg-gold/20 px-2 py-0.5 text-[10px] font-bold text-accent">
                  Join
                </span>
              ) : activeBoard ? (
                <span className="mt-0.5 text-[10px] font-medium text-muted">Open</span>
              ) : null}
              <span className="sr-only">, {STATE_TEXT[level.state]}</span>
            </>
          );

          return (
            <li key={level.code} aria-current={current ? "step" : undefined} className="relative flex flex-col items-center text-center">
              {i > 0 ? (
                <span
                  aria-hidden="true"
                  className={`absolute top-6 right-1/2 h-0.5 w-full ${done || current || isUnlocked ? "bg-gold" : "bg-line"}`}
                />
              ) : null}
              {activeBoard ? (
                <Link
                  href={`/board?group=${activeBoard.group.id}`}
                  aria-label={`Open ${level.display_name} board (${activeBoard.group.name})`}
                  className="group flex flex-col items-center rounded-xl p-1 transition-transform hover:scale-105"
                >
                  {inner}
                </Link>
              ) : isUnlocked ? (
                <button
                  type="button"
                  onClick={() => {
                    setInfoText(null);
                    setShowOffer(true);
                  }}
                  aria-label={`Join unlocked ${level.display_name} board`}
                  className="group flex cursor-pointer flex-col items-center rounded-xl p-1 transition-transform hover:scale-105"
                >
                  {inner}
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => {
                    if (done) {
                      setInfoText(`You have completed ${level.display_name}.`);
                    } else if (prevLevelName) {
                      setInfoText(
                        `${level.display_name} is locked — receive 4 confirmed Spark gifts as a Legend on ${prevLevelName} to unlock it.`,
                      );
                    } else {
                      setInfoText(`You are currently at ${level.display_name}.`);
                    }
                  }}
                  aria-label={`Check eligibility for ${level.display_name}`}
                  className="group flex cursor-pointer flex-col items-center rounded-xl p-1 opacity-90 hover:opacity-100"
                >
                  {inner}
                </button>
              )}
            </li>
          );
        })}
      </ol>

      {infoText ? (
        <p role="status" className="rounded-xl border border-line bg-panel-raised px-3.5 py-2 text-xs text-muted">
          {infoText}
        </p>
      ) : null}

      {showOffer && pendingOffer ? (
        <BoardUpgradeOfferModal offer={pendingOffer} onDismiss={() => setShowOffer(false)} />
      ) : null}
    </div>
  );
}
