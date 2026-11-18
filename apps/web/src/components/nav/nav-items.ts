import type { ComponentType, SVGProps } from "react";
import {
  BellIcon,
  BoardIcon,
  ChatIcon,
  CommunityIcon,
  HelpIcon,
  HomeIcon,
  InviteIcon,
  JourneyIcon,
  UserIcon,
} from "@/components/ui/icons";

export type NavItem = {
  href: string;
  label: string;
  icon: ComponentType<SVGProps<SVGSVGElement> & { size?: number }>;
  /** Shown in the phone bottom bar; the rest go under "More". */
  primary: boolean;
  badgeKey?: "chat" | "notifications";
};

/** The nine destinations from PRD §5, identical on phone and desktop. */
export function navItems(base: string): NavItem[] {
  return [
    { href: `${base}/home`, label: "Home", icon: HomeIcon, primary: true },
    { href: `${base}/board`, label: "My Board", icon: BoardIcon, primary: true },
    { href: `${base}/journey`, label: "My Journey", icon: JourneyIcon, primary: false },
    { href: `${base}/invitations`, label: "Invitations", icon: InviteIcon, primary: false },
    { href: `${base}/community`, label: "Community", icon: CommunityIcon, primary: false },
    { href: `${base}/chat`, label: "Board Chat", icon: ChatIcon, primary: true, badgeKey: "chat" },
    { href: `${base}/notifications`, label: "Notifications", icon: BellIcon, primary: true, badgeKey: "notifications" },
    { href: `${base}/profile`, label: "Profile", icon: UserIcon, primary: false },
    { href: `${base}/support`, label: "Support", icon: HelpIcon, primary: false },
  ];
}
