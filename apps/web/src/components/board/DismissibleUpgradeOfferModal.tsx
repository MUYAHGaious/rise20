"use client";

import { useCallback, useSyncExternalStore } from "react";
import { BoardUpgradeOfferModal } from "@/components/board/BoardUpgradeOfferModal";
import type { components } from "@/lib/api/schema";

type BoardUpgradeOffer = components["schemas"]["BoardUpgradeOfferOut"];

const DISMISS_EVENT = "rise20:upgrade-dismissed";

function subscribe(callback: () => void) {
  window.addEventListener("storage", callback);
  window.addEventListener(DISMISS_EVENT, callback);
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(DISMISS_EVENT, callback);
  };
}

/**
 * Wraps the compulsory upgrade popup so members can temporarily close it
 * (still no Decline button — the 24-hour countdown keeps running) to browse
 * Home and reopen it anytime by clicking the unlocked level in their journey.
 */
export function DismissibleUpgradeOfferModal({ offer }: { offer: BoardUpgradeOffer }) {
  const storageKey = `rise20:dismissed-upgrade:${offer.id}`;

  const getSnapshot = useCallback(() => {
    try {
      return window.sessionStorage.getItem(storageKey) === "1";
    } catch {
      return false;
    }
  }, [storageKey]);

  // Default hidden on server render to avoid flashing the modal if already dismissed.
  const hidden = useSyncExternalStore(subscribe, getSnapshot, () => true);

  if (hidden) return null;

  return (
    <BoardUpgradeOfferModal
      offer={offer}
      onDismiss={() => {
        try {
          window.sessionStorage.setItem(storageKey, "1");
        } catch {
          // ignore storage errors
        }
        window.dispatchEvent(new Event(DISMISS_EVENT));
      }}
    />
  );
}
