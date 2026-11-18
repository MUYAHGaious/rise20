import { AppShell } from "@/components/nav/AppShell";
import { PrototypeBanner } from "@/components/ui/PrototypeBanner";
import { dashboard } from "@/prototype/fixtures";

export default function MemberPrototypeLayout({ children }: LayoutProps<"/prototype">) {
  return (
    <>
      <PrototypeBanner />
      <AppShell
        base="/prototype"
        badges={{ chat: dashboard.unread_chat, notifications: dashboard.unread_notifications }}
        member={{ name: dashboard.display_name, initials: dashboard.initials }}
      >
        {children}
      </AppShell>
    </>
  );
}
