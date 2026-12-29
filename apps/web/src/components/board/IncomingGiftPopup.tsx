"use client";

import { motion } from "motion/react";
import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState } from "react";
import { Emblem } from "@/components/brand/Emblem";
import { CrossIcon } from "@/components/ui/icons";
import { buttonPrimary } from "@/components/ui/layout";
import { api } from "@/lib/api/client";
import { celebrate } from "@/lib/celebrate";

/**
 * Animated popup shown to a board's Legend when a new member joins and gifts
 * them (including when a previous board's Legend unlocks and joins this board).
 */
export function IncomingGiftPopup({
  notificationId,
  giver,
  boardName,
  groupId,
}: {
  notificationId: string;
  giver: string;
  boardName: string;
  groupId?: string | null;
}) {
  const router = useRouter();
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const [busy, setBusy] = useState(false);
  const [dismissed, setDismissed] = useState(false);
  const markedRef = useRef(false);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog || dismissed) return;
    if (!dialog.open) {
      dialog.showModal();
      void celebrate();
    }
  }, [dismissed]);

  async function markRead() {
    if (markedRef.current) return;
    markedRef.current = true;
    await api.PATCH("/api/v1/notifications/{notification_id}/read", {
      params: { path: { notification_id: notificationId } },
    });
  }

  async function handleAction(openBoard: boolean) {
    setBusy(true);
    await markRead();
    setBusy(false);
    setDismissed(true);
    ref.current?.close();
    if (openBoard) {
      router.push(groupId ? `/board?group=${groupId}` : "/board");
    }
    router.refresh();
  }

  if (dismissed) return null;

  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onClose={() => {
        if (!markedRef.current) {
          void markRead().then(() => router.refresh());
        }
        setDismissed(true);
      }}
      onClick={(e) => {
        if (e.target === e.currentTarget) void handleAction(false);
      }}
      className="m-auto w-[calc(100%-2rem)] max-w-md rounded-2xl border border-gold/60 bg-panel p-0 text-fg shadow-2xl"
    >
      <motion.div
        initial={{ y: 24, opacity: 0, scale: 0.94 }}
        animate={{ y: 0, opacity: 1, scale: 1 }}
        transition={{ type: "spring", stiffness: 360, damping: 28 }}
        className="relative p-6 text-center"
      >
        <button
          type="button"
          onClick={() => void handleAction(false)}
          aria-label="Close gift notice"
          className="absolute top-3 right-3 grid size-10 place-items-center rounded-full text-muted hover:bg-panel-raised hover:text-fg"
        >
          <CrossIcon size={18} />
        </button>

        <div className="mx-auto mb-3 flex justify-center">
          <Emblem name="star" size={58} />
        </div>
        <h2 id={titleId} className="font-display text-2xl font-bold tracking-tight">
          Incoming gift!
        </h2>
        <p className="mt-3 text-sm leading-relaxed text-muted">
          <span className="font-semibold text-fg">{giver}</span> joined{" "}
          <span className="font-semibold text-fg">{boardName}</span> and recorded a gift for you.
          Confirm receipt once it arrives.
        </p>

        <button
          type="button"
          autoFocus
          disabled={busy}
          onClick={() => void handleAction(true)}
          className={`${buttonPrimary} mt-6 w-full`}
        >
          {busy ? "Opening…" : "View & confirm gift"}
        </button>
      </motion.div>
    </dialog>
  );
}
