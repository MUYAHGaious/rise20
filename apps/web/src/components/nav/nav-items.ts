import type { ComponentType } from "react";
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
  type IconProps,
} from "@/components/ui/icons";

export type NavKey = "home" | "board" | "journey" | "invitations" | "community" | "chat" | "notifications" | "profile" | "support";

export type NavItem = {
  href: string;
  /** Key under "nav" in the message files. */
  key: NavKey;
  icon: ComponentType<IconProps>;
  /** Shown in the phone bottom bar; the rest go under "More". */
  primary: boolean;
  badgeKey?: "chat" | "notifications";
};

/** The nine destinations from PRD §5, identical on phone and desktop. */
export function navItems(base: string): NavItem[] {
  return [
    { href: `${base}/home`, key: "home", icon: HomeIcon, primary: true },
    { href: `${base}/board`, key: "board", icon: BoardIcon, primary: true },
    { href: `${base}/journey`, key: "journey", icon: JourneyIcon, primary: false },
    { href: `${base}/invitations`, key: "invitations", icon: InviteIcon, primary: false },
    { href: `${base}/community`, key: "community", icon: CommunityIcon, primary: false },
    { href: `${base}/chat`, key: "chat", icon: ChatIcon, primary: true, badgeKey: "chat" },
    { href: `${base}/notifications`, key: "notifications", icon: BellIcon, primary: true, badgeKey: "notifications" },
    { href: `${base}/profile`, key: "profile", icon: UserIcon, primary: false },
    { href: `${base}/support`, key: "support", icon: HelpIcon, primary: false },
  ];
}
