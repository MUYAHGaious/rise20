import type { Metadata } from "next";
import Link from "next/link";
import { ChatRoom } from "@/components/chat/ChatRoom";
import { EmptyState } from "@/components/ui/EmptyState";
import { buttonSecondary } from "@/components/ui/layout";
import { requireMember } from "@/lib/api/server";

export const metadata: Metadata = { title: "Board Chat" };

export default async function ChatPage() {
  const { api, me } = await requireMember();
  const { data: channels } = await api.GET("/api/v1/channels");
  const channel = channels?.items[0];
  if (!channel) {
    return (
      <>
        <h1 className="sr-only">Board Chat</h1>
        <EmptyState
          emblem="chat"
          lottie="group-chat"
          title="No board chat yet"
          text="Your board’s private chat opens as soon as you have a position on a board."
          action={
            <Link href="/board" className={buttonSecondary}>
              Go to My Board
            </Link>
          }
        />
      </>
    );
  }
  const [{ data: page }, { data: board }] = await Promise.all([
    api.GET("/api/v1/channels/{channel_id}/messages", { params: { path: { channel_id: channel.id }, query: { limit: 50 } } }),
    api.GET("/api/v1/groups/current"),
  ]);
  const members = board?.seats.filter((s) => s.occupant).length ?? 0;
  return (
    <ChatRoom
      channelId={channel.id}
      channelName={channel.name}
      me={{ member_id: me.id, display_name: me.display_name, initials: me.initials, avatar_url: me.avatar_url }}
      initial={page?.items ?? []}
      hasMore={page?.has_more ?? false}
      members={members}
      lastReadBefore={channel.last_seq - channel.unread}
    />
  );
}
