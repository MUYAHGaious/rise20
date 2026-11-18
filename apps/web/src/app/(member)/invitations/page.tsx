import type { Metadata } from "next";
import { InvitationManager } from "@/components/invitations/InvitationManager";
import { requireMember } from "@/lib/api/server";

export const metadata: Metadata = { title: "Invitations" };

export default async function InvitationsPage() {
  const { api } = await requireMember();
  const { data } = await api.GET("/api/v1/invitations", { params: { query: { limit: 50 } } });
  return <InvitationManager initial={data?.items ?? []} />;
}
