import { useId } from "react";

/**
 * RISE 20 logo. The mark is the top of the board itself: one seat above two
 * above three, rising to a point, in gold on a navy tile.
 */
export function LogoMark({ size = 36, className = "" }: { size?: number; className?: string }) {
  const id = useId();
  const gold = `url(#${id}-g)`;
  return (
    <svg width={size} height={size} viewBox="0 0 48 48" aria-hidden="true" focusable="false" className={`shrink-0 ${className}`}>
      <defs>
        <linearGradient id={`${id}-g`} x1="8" y1="6" x2="40" y2="42" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#e7c16f" />
          <stop offset="0.500" stopColor="#e7c16f" />
          <stop offset="1" stopColor="#e7c16f" />
        </linearGradient>
        <linearGradient id={`${id}-n`} x1="4" y1="4" x2="44" y2="44" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#101b30" />
          <stop offset="0.600" stopColor="#101b30" />
          <stop offset="1" stopColor="#101b30" />
        </linearGradient>
      </defs>
      <rect x="2" y="2" width="44" height="44" rx="13" fill={`url(#${id}-n)`} />
      <path d="M24 13.500 16.500 23.500M24 13.500l7.500 10M16.500 23.500 10.500 34M16.500 23.500 24 34M31.500 23.500 24 34M31.500 23.500l6 10.500" fill="none" stroke={gold} strokeOpacity="0.450" strokeWidth="1.500" strokeLinecap="round" />
      <circle cx="24" cy="13" r="4.200" fill={gold} />
      <circle cx="16.500" cy="23.500" r="3.600" fill={gold} />
      <circle cx="31.500" cy="23.500" r="3.600" fill={gold} />
      <circle cx="10.500" cy="34.500" r="3" fill={gold} />
      <circle cx="24" cy="34.500" r="3" fill={gold} />
      <circle cx="37.500" cy="34.500" r="3" fill={gold} />
    </svg>
  );
}

export function Logo({ size = 36, onDark = false, className = "" }: { size?: number; onDark?: boolean; className?: string }) {
  return (
    <span className={`inline-flex shrink-0 items-center gap-2 whitespace-nowrap sm:gap-2.5 ${className}`}>
      <LogoMark size={size} />
      <span className={`font-display font-bold tracking-tight whitespace-nowrap ${onDark ? "text-white" : "text-fg"}`} style={{ fontSize: size * 0.56 }}>
        RISE <span className={onDark ? "text-gold" : "text-accent"}>20</span>
      </span>
    </span>
  );
}
