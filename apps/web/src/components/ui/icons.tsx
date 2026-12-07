/**
 * Interface icons: Phosphor (MIT), in the two-tone "duotone" weight so they
 * carry the brand's navy with a soft tint. Small status marks use bold.
 * Always decorative: pair with visible text or an accessible name on the control.
 */
import {
  Bell,
  CaretLeft,
  CaretRight,
  ChatCircleDots,
  Check,
  Clock,
  Crown,
  DotsThree,
  EnvelopeSimple,
  Flag,
  FlagBanner,
  House,
  LinkSimple,
  ListBullets,
  LockSimple,
  PaperPlaneRight,
  Phone,
  Plus,
  Question,
  ShieldCheck,
  SquaresFour,
  TreeStructure,
  User,
  UsersThree,
  WhatsappLogo,
  X,
} from "@phosphor-icons/react/dist/ssr";
import type { ComponentType } from "react";

export type IconProps = { size?: number; className?: string };
type Weight = "duotone" | "bold" | "fill";
type PhosphorIcon = ComponentType<{ size?: number; className?: string; weight?: Weight; "aria-hidden"?: boolean }>;

function make(Glyph: PhosphorIcon, weight: Weight = "duotone") {
  function Icon({ size = 22, className }: IconProps) {
    return <Glyph size={size} className={className} weight={weight} aria-hidden />;
  }
  return Icon;
}

export const HomeIcon = make(House);
export const BoardIcon = make(TreeStructure);
export const JourneyIcon = make(FlagBanner);
export const InviteIcon = make(LinkSimple);
export const CommunityIcon = make(UsersThree);
export const ChatIcon = make(ChatCircleDots);
export const BellIcon = make(Bell);
export const UserIcon = make(User);
export const HelpIcon = make(Question);
export const MoreIcon = make(DotsThree, "bold");
export const CheckIcon = make(Check, "bold");
export const ClockIcon = make(Clock, "bold");
export const CrossIcon = make(X, "bold");
export const PlusIcon = make(Plus, "bold");
export const ShieldIcon = make(ShieldCheck);
export const PhoneIcon = make(Phone);
export const MailIcon = make(EnvelopeSimple);
export const MessageIcon = make(WhatsappLogo);
export const LockIcon = make(LockSimple);
export const ChevronLeftIcon = make(CaretLeft, "bold");
export const ChevronRightIcon = make(CaretRight, "bold");
export const ListIcon = make(ListBullets, "bold");
export const SendIcon = make(PaperPlaneRight, "fill");
export const FlagIcon = make(Flag);
export const GridIcon = make(SquaresFour);
export const CrownIcon = make(Crown, "fill");
