import Image from "next/image";

/** 3D icons in /public/3d (Microsoft Fluent Emoji, MIT). Decorative unless `label` is given. */
export type Icon3DName =
  | "genesis"
  | "ignite"
  | "ascend"
  | "summit"
  | "apex"
  | "trophy"
  | "medal"
  | "party"
  | "star"
  | "handshake"
  | "shield"
  | "bell";

export function Icon3D({ name, size = 40, label, className = "" }: { name: Icon3DName; size?: number; label?: string; className?: string }) {
  return (
    <Image
      src={`/3d/${name}.png`}
      width={size}
      height={size}
      alt={label ?? ""}
      aria-hidden={label ? undefined : true}
      className={`select-none ${className}`}
      draggable={false}
    />
  );
}

/** The icon for each of the five levels (PRD §9). */
export const LEVEL_ICON: Record<string, Icon3DName> = {
  GENESIS: "genesis",
  IGNITE: "ignite",
  ASCEND: "ascend",
  SUMMIT: "summit",
  APEX: "apex",
};
