"use client";

import { motion } from "motion/react";
import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState } from "react";
import { CrossIcon } from "@/components/ui/icons";
import { buttonPrimary, buttonSecondary } from "@/components/ui/layout";
import { LottiePlayer } from "@/components/ui/LottiePlayer";
import { api, errorMessage } from "@/lib/api/client";
import { celebrate } from "@/lib/celebrate";

/**
 * Animated popup shown to a board's Legend when a new member joins and gifts
 * them (including when a previous board's Legend unlocks and joins this board
 * or a Spark clicks Gifted on their seat card).
 */
export function IncomingGiftPopup({
  notificationId,
  giver,
  boardName,
  groupId,
  giftId = null,
}: {
  notificationId: string;
  giver: string;
  boardName: string;
  groupId?: string | null;
  giftId?: string | null;
}) {
  const router = useRouter();
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const [busy, setBusy] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState<string | null>(null);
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

  async function handleConfirm() {
    if (!giftId) return;
    setConfirming(true);
    setError(null);
    const { error: err } = await api.POST("/api/v1/gifts/{gift_id}/confirm", {
      params: { path: { gift_id: giftId } },
    });
    if (err) {
      setConfirming(false);
      setError(errorMessage(err));
      return;
    }
    await markRead();
    setConfirming(false);
    setDismissed(true);
    ref.current?.close();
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
          <LottiePlayer name="coins" loop className="mx-auto h-28 w-36" />
        </div>
        <h2 id={titleId} className="font-display text-2xl font-bold tracking-tight">
          Incoming gift!
        </h2>
        <p className="mt-3 text-sm leading-relaxed text-muted">
          <span className="font-semibold text-fg">{giver}</span> marked their gift as sent on{" "}
          <span className="font-semibold text-fg">{boardName}</span>. Once you have received it,
          confirm below so their seat and the board update automatically.
        </p>

        {error ? (
          <p role="alert" className="mt-4 rounded-xl bg-declined/10 px-3 py-2 text-sm text-declined-text">
            {error}
          </p>
        ) : null}

        {giftId ? (
          <div className="mt-6 grid gap-2">
            <button
              type="button"
              autoFocus
              disabled={busy || confirming}
              onClick={() => void handleConfirm()}
              className={`${buttonPrimary} w-full`}
            >
              {confirming ? "Confirming…" : "Confirm gift received"}
            </button>
            <button
              type="button"
              disabled={busy || confirming}
              onClick={() => void handleAction(true)}
              className={`${buttonSecondary} w-full`}
            >
              {busy ? "Opening…" : "View board"}
            </button>
          </div>
        ) : (
          <button
            type="button"
            autoFocus
            disabled={busy}
            onClick={() => void handleAction(true)}
            className={`${buttonPrimary} mt-6 w-full`}
          >
            {busy ? "Opening…" : "View & confirm gift"}
          </button>
        )}
      </motion.div>
    </dialog>
  );
}
