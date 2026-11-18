"use client";

import { useEffect, useState } from "react";
import type { BoardView, MemberCard } from "@/lib/api/types";
import { shortName } from "@/lib/board";
import { celebrate } from "@/lib/celebrate";
import { Board } from "./Board";

/**
 * Prototype only: shows how the board reacts to a live update. A few seconds
 * after opening, one pending seat is confirmed, the way a real update will
 * arrive from the server's event stream once the API is connected.
 */
export function LiveBoardDemo({ board, cards, chatHref }: { board: BoardView; cards: Partial<Record<number, MemberCard>>; chatHref: string }) {
  const [live, setLive] = useState(board);
  const [announcement, setAnnouncement] = useState<string | null>(null);

  useEffect(() => {
    const target = board.seats.find((s) => s.status === "pending" && s.review);
    if (!target?.occupant) return;
    const name = shortName(target.occupant.display_name);
    const confirm = window.setTimeout(() => {
      setLive((b) => ({
        ...b,
        seats: b.seats.map((s) =>
          s.index === target.index && s.review
            ? { ...s, status: "confirmed", review: { ...s.review, status: "confirmed" }, accessible_label: s.accessible_label.replace(/pending$/, "confirmed") }
            : s,
        ),
      }));
      setAnnouncement(`${name} was confirmed just now`);
      void celebrate();
    }, 4000);
    const clear = window.setTimeout(() => setAnnouncement(null), 9000);
    return () => {
      window.clearTimeout(confirm);
      window.clearTimeout(clear);
    };
  }, [board]);

  return <Board board={live} cards={cards} chatHref={chatHref} announcement={announcement} />;
}
