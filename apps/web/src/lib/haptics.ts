export type HapticKind = "tap" | "confirm" | "celebrate";

const PATTERNS: Record<HapticKind, number | number[]> = {
  tap: 8,
  confirm: [12, 35, 12],
  celebrate: [14, 40, 14, 40, 22],
};

/**
 * Subtle tactile vibration for supported mobile browsers (e.g. Android Chrome).
 * Silently no-ops on desktop, iOS Safari, or when the user prefers reduced motion.
 */
export function vibrate(kind: HapticKind = "tap"): void {
  if (typeof window === "undefined") return;
  if (typeof navigator === "undefined" || typeof navigator.vibrate !== "function") return;
  if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
  try {
    navigator.vibrate(PATTERNS[kind]);
  } catch {
    /* Ignore blocked vibration calls before user gesture. */
  }
}
