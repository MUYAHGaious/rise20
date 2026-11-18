import type { Metadata } from "next";
import { LiveBoardDemo } from "@/components/board/LiveBoardDemo";
import type { MemberCard } from "@/lib/api/types";
import { board, memberCard } from "@/prototype/fixtures";

export const metadata: Metadata = { title: "My Board" };

export default function BoardPage() {
  const cards: Partial<Record<number, MemberCard>> = {};
  for (const seat of board.seats) {
    const card = memberCard(seat.index);
    if (card) cards[seat.index] = card;
  }
  return (
    <>
      <h1 className="sr-only">My Board</h1>
      <LiveBoardDemo board={board} cards={cards} chatHref="/prototype/chat" />
    </>
  );
}
