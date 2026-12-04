"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

/**
 * Keeps the board live: re-fetches the page data on an interval while the tab
 * is visible, so splits, confirmations and gifts appear without a manual
 * refresh (brief §9, real-time board updates).
 */
export function BoardPoller({ seconds = 15 }: { seconds?: number }) {
  const router = useRouter();
  useEffect(() => {
    const id = setInterval(() => {
      if (document.visibilityState === "visible") router.refresh();
    }, seconds * 1000);
    return () => clearInterval(id);
  }, [router, seconds]);
  return null;
}
