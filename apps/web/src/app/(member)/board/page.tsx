import type { Metadata } from "next";
import Link from "next/link";
import { Board } from "@/components/board/Board";
import { BoardPoller } from "@/components/board/BoardPoller";
import { GiftLedger } from "@/components/board/GiftLedger";
import { ProgressionMeter } from "@/components/board/ProgressionMeter";
import { ReviewQueue } from "@/components/board/ReviewQueue";
import { ShareBoardLink } from "@/components/board/ShareBoardLink";
import { SplitBoardButton } from "@/components/board/SplitBoardButton";
import { EmptyState } from "@/components/ui/EmptyState";
import { buttonSecondary } from "@/components/ui/layout";
import type { MemberCard } from "@/lib/api/types";
import { isStaff, requireMember } from "@/lib/api/server";

export const metadata: Metadata = { title: "My Board" };

export default async function BoardPage() {
  const { api, me } = await requireMember();
  const [{ data: board }, { data: reviews }, { data: types }, { data: gifts }] = await Promise.all([
    api.GET("/api/v1/groups/current"),
    api.GET("/api/v1/status-reviews", { params: { query: { status: "pending", limit: 50 } } }),
    api.GET("/api/v1/review-types"),
    api.GET("/api/v1/gifts", { params: { query: { limit: 50 } } }),
  ]);
  if (!board) {
    return (
      <>
        <h1 className="sr-only">My Board</h1>
        <EmptyState
          emblem="genesis"
          title="You’re not on a board yet"
          text="Members invited by someone already on a board join it automatically. The RISE 20 team places everyone else. You’ll get a notification as soon as you have a position."
          action={
            <Link href="/support" className={buttonSecondary}>
              Contact support
            </Link>
          }
        />
      </>
    );
  }
  const occupants = board.seats.flatMap((s) => (s.occupant ? [{ index: s.index, id: s.occupant.member_id }] : []));
  const cards: Partial<Record<number, MemberCard>> = {};
  const loaded = await Promise.all(
    occupants.map((o) => api.GET("/api/v1/members/{member_id}/public-profile", { params: { path: { member_id: o.id } } })),
  );
  occupants.forEach((o, i) => {
    const card = loaded[i]?.data;
    if (card) cards[o.index] = card;
  });
  const canReview = (reviews?.items.length ?? 0) > 0;
  const staff = isStaff(me.role);
  const mySeat = board.my_seat_index;
  return (
    <>
      <h1 className="sr-only">My Board</h1>
      <BoardPoller />
      {/* Hidden in portrait: the rotated board stage covers it; the stage has its own. */}
      <div className="portrait-hidden mb-3 flex justify-end">
        <ShareBoardLink groupId={board.group.id} />
      </div>
      <Board board={board} cards={cards} chatHref="/chat" reviewTypes={types?.items ?? []} canOpenReviews={staff} />
      <ProgressionMeter seats={board.seats} />
      {staff ? <SplitBoardButton groupId={board.group.id} /> : null}
      <GiftLedger
        gifts={gifts?.items ?? []}
        group={board.group.id}
        myId={me.id}
        isLegend={mySeat === 1}
        isSpark={mySeat !== null && mySeat >= 8}
        isStaff={staff}
      />
      {canReview && reviews ? <ReviewQueue items={reviews.items} /> : null}
    </>
  );
}
