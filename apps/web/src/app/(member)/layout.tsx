import { AppShell } from "@/components/nav/AppShell";
import { LiveUpdates } from "@/components/live/LiveUpdates";
import { isStaff, requireMember } from "@/lib/api/server";

export default async function MemberLayout({ children }: LayoutProps<"/">) {
  const { api, me } = await requireMember();
  const { data: summary } = await api.GET("/api/v1/dashboard/summary");
  return (
    <AppShell
      base=""
      badges={{ chat: summary?.unread_chat ?? 0, notifications: summary?.unread_notifications ?? 0 }}
      member={{ name: me.display_name, initials: me.initials }}
      staff={isStaff(me.role)}
    >
      <LiveUpdates />
      {children}
    </AppShell>
  );
}
