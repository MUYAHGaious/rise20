"use client";

import { useEffect } from "react";
import { vibrate } from "@/lib/haptics";

/** Triggers a subtle haptic pulse on enabled button and haptic link taps globally. */
export function HapticListener() {
  useEffect(() => {
    function onPointerDown(e: PointerEvent) {
      if (e.button !== 0 && e.pointerType === "mouse") return;
      const target = e.target as Element | null;
      if (!target) return;
      const el = target.closest("button:not(:disabled), [data-haptic]");
      if (el) vibrate("tap");
    }
    document.addEventListener("pointerdown", onPointerDown, { passive: true });
    return () => document.removeEventListener("pointerdown", onPointerDown);
  }, []);
  return null;
}
