import { useId, type ReactNode } from "react";

/**
 * RISE 20 brand emblems, drawn for this product: a gold hexagonal seal with a
 * navy face and a gold glyph. One family covers the five levels and the
 * activity icons, so everything reads as the same brand.
 */
export type EmblemName =
  | "genesis"
  | "ignite"
  | "ascend"
  | "summit"
  | "apex"
  | "confirmed"
  | "bell"
  | "chat"
  | "star";

const stroke = { fill: "none", strokeWidth: 3.6, strokeLinecap: "round", strokeLinejoin: "round" } as const;

function glyph(name: EmblemName, gold: string): ReactNode {
  switch (name) {
    case "genesis":
      return (
        <>
          <path d="M32 45V31" stroke={gold} {...stroke} />
          <path d="M32 34c-7.500 0-11-4-11-10 7 0 11 3.500 11 10Z" fill={gold} />
          <path d="M32 30c0-6.500 4-10 11-10 0 6.500-4 10-11 10Z" fill={gold} />
        </>
      );
    case "ignite":
      return <path d="M32.500 17c1.500 6.500 9.500 9.500 9.500 18a10 10 0 0 1-20 0c0-4.500 2-7 4.500-9 0 3.500 1.200 5 3.200 5 0-5.500.300-10 2.800-14Z" fill={gold} />;
    case "ascend":
      return (
        <>
          <path d="m21 33 11-11 11 11" stroke={gold} {...stroke} />
          <path d="m21 44 11-11 11 11" stroke={gold} {...stroke} />
        </>
      );
    case "summit":
      return (
        <>
          <path d="m16 46 12-19 5.500 7.500L37 30l11 16Z" fill={gold} />
          <path d="M28 27v-9l7.500 3-7.500 3" stroke={gold} {...stroke} strokeWidth={2.6} />
        </>
      );
    case "apex":
      return (
        <>
          <path d="m19.500 40-2.500-15 8.500 6.500L32 21l6.500 10.500L47 25l-2.500 15Z" fill={gold} />
          <path d="M20.500 45.500h23" stroke={gold} {...stroke} />
        </>
      );
    case "confirmed":
      return <path d="m22 33 7 7 13-14.500" stroke={gold} {...stroke} strokeWidth={4.200} />;
    case "bell":
      return (
        <>
          <path d="M32 19a8.500 8.500 0 0 0-8.500 8.500V35L20 41h24l-3.500-6v-7.500A8.500 8.500 0 0 0 32 19Z" fill={gold} />
          <path d="M28.500 44.500a3.500 3.500 0 0 0 7 0" stroke={gold} {...stroke} strokeWidth={2.800} />
        </>
      );
    case "chat":
      return <path d="M20 22h24v17H31.500L25 44.500V39h-5Z" fill={gold} stroke={gold} strokeWidth={2} strokeLinejoin="round" />;
    case "star":
      return <path d="m32 18 4.300 9.200 10 1.200-7.400 6.900 2 9.900L32 40.200l-8.900 5 2-9.900-7.400-6.900 10-1.200Z" fill={gold} stroke={gold} strokeWidth={1.500} strokeLinejoin="round" />;
  }
}

export function Emblem({
  name,
  size = 40,
  dim = false,
  label,
  className = "",
}: {
  name: EmblemName;
  size?: number;
  /** Greyed out, for levels not reached yet. */
  dim?: boolean;
  label?: string;
  className?: string;
}) {
  const id = useId();
  const gold = `url(#${id}-gold)`;
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 64 64"
      role={label ? "img" : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
      focusable="false"
      className={`shrink-0 ${dim ? "opacity-50 grayscale" : ""} ${className}`}
    >
      <defs>
        <linearGradient id={`${id}-gold`} x1="10" y1="6" x2="54" y2="58" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#f8e7bb" />
          <stop offset="0.450" stopColor="#e7c16f" />
          <stop offset="1" stopColor="#b3862f" />
        </linearGradient>
        <linearGradient id={`${id}-navy`} x1="14" y1="12" x2="50" y2="54" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#2a4168" />
          <stop offset="0.600" stopColor="#101b30" />
          <stop offset="1" stopColor="#0b1220" />
        </linearGradient>
      </defs>
      {/* Gold seal */}
      <path d="M32 5 55.400 18.500v27L32 59 8.600 45.500v-27Z" fill={gold} stroke={gold} strokeWidth={4} strokeLinejoin="round" />
      {/* Navy face */}
      <path d="M32 11.500 49.700 21.800v20.400L32 52.500 14.300 42.200V21.800Z" fill={`url(#${id}-navy)`} stroke={`url(#${id}-navy)`} strokeWidth={2} strokeLinejoin="round" />
      {glyph(name, gold)}
    </svg>
  );
}

/** The emblem for each of the five levels (PRD §9). */
export const LEVEL_EMBLEM: Record<string, EmblemName> = {
  GENESIS: "genesis",
  IGNITE: "ignite",
  ASCEND: "ascend",
  SUMMIT: "summit",
  APEX: "apex",
};
