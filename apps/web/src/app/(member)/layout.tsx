import { AppShell } from "@/components/nav/AppShell";
import { LiveUpdates } from "@/components/live/LiveUpdates";
import { BoardSplitCelebration } from "@/components/board/BoardSplitCelebration";
import { BoardUpgradeOfferModal } from "@/components/board/BoardUpgradeOfferModal";
import { IncomingGiftPopup } from "@/components/board/IncomingGiftPopup";
import { isStaff, requireMember } from "@/lib/api/server";

export default async function MemberLayout({ children }: LayoutProps<"/">) {
  const { api, me } = await requireMember();
  const [{ data: summary }, { data: pendingUpgrade }, { data: notes }] = await Promise.all([
    api.GET("/api/v1/dashboard/summary"),
    api.GET("/api/v1/board-upgrades/pending"),
    api.GET("/api/v1/notifications", { params: { query: { limit: 20 } } }),
  ]);
  const splitNote = notes?.items.find((n) => !n.read && n.event_type === "board.split") ?? null;
  const giftNote = notes?.items.find((n) => !n.read && n.event_type === "gift.pending") ?? null;
  const offer = pendingUpgrade?.offer ?? null;
  return (
    <AppShell
      base=""
      badges={{ chat: summary?.unread_chat ?? 0, notifications: summary?.unread_notifications ?? 0 }}
      member={{ name: me.display_name, initials: me.initials }}
      staff={isStaff(me.role)}
    >
      <LiveUpdates />
      {offer ? (
        <BoardUpgradeOfferModal offer={offer} />
      ) : splitNote ? (
        <BoardSplitCelebration
          notificationId={splitNote.id}
          oldBoard={splitNote.params.old_board ?? "your previous board"}
          newBoard={splitNote.params.new_board ?? "your new board"}
          oldLevel={splitNote.params.old_level ?? "previous"}
          newLevel={splitNote.params.new_level ?? "next"}
          newLevelCode={splitNote.params.new_level_code ?? "IGNITE"}
          oldRole={splitNote.params.old_role ?? "member"}
          newRole={splitNote.params.new_role ?? "member"}
          branch={splitNote.params.branch ?? "left"}
        />
      ) : giftNote ? (
        <IncomingGiftPopup
          notificationId={giftNote.id}
          giver={giftNote.params.giver ?? "A new Spark"}
          boardName={giftNote.params.board ?? "your board"}
          groupId={giftNote.params.group_id ?? null}
        />
      ) : null}
      {children}
    </AppShell>
  );
}
