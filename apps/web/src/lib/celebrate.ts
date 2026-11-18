/** A short burst of navy and gold confetti. Skipped when the user prefers reduced motion. */
export async function celebrate(): Promise<void> {
  if (typeof window === "undefined") return;
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const { default: confetti } = await import("canvas-confetti");
  const colors = ["#e7c16f", "#f3dca8", "#101b30", "#22344d", "#ffffff"];
  const shared = { colors, ticks: 160, gravity: 1.1, scalar: 0.9, disableForReducedMotion: true };
  void confetti({ ...shared, particleCount: 70, spread: 75, origin: { x: 0.5, y: 0.35 } });
  window.setTimeout(() => {
    void confetti({ ...shared, particleCount: 35, angle: 60, spread: 55, origin: { x: 0, y: 0.6 } });
    void confetti({ ...shared, particleCount: 35, angle: 120, spread: 55, origin: { x: 1, y: 0.6 } });
  }, 180);
}
