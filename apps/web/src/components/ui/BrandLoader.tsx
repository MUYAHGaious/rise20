"use client";

import { LottiePlayer } from "@/components/ui/LottiePlayer";

/**
 * Branded RISE 20 loading screen with the isometric wave blocks Lottie animation.
 * Shows no fake delay — fades cleanly while real server content streams in.
 */
export function BrandLoader({ fullScreen = false }: { fullScreen?: boolean }) {
  return (
    <div
      role="status"
      aria-label="Loading RISE 20"
      className={`flex flex-col items-center justify-center gap-4 px-6 text-center ${
        fullScreen ? "min-h-dvh bg-[var(--page)]" : "min-h-[60svh]"
      }`}
    >
      <div className="relative grid size-28 place-items-center">
        <LottiePlayer name="isometric-blocks" loop className="size-28" />
      </div>
      <div className="grid gap-1">
        <p className="font-display text-sm font-bold tracking-[0.22em] text-fg uppercase">
          RISE <span className="text-accent">20</span>
        </p>
        <p className="text-xs text-muted">Loading your space…</p>
      </div>
    </div>
  );
}
