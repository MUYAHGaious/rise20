import type { Metadata } from "next";
import { ChatRoom } from "@/components/chat/ChatRoom";
import { CURRENT_MEMBER_SEAT, board, messages } from "@/prototype/fixtures";

export const metadata: Metadata = { title: "Board Chat" };

export default function ChatPage() {
  const me = board.seats[CURRENT_MEMBER_SEAT - 1]?.occupant;
  if (!me) throw new Error("The prototype member must have a seat");
  return <ChatRoom channelName={`${board.group.level.display_name} Board Chat`} me={me} initial={messages} members={board.seats.filter((s) => s.occupant).length} />;
}
