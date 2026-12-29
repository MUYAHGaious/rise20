"use client";

import { motion } from "motion/react";
import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState } from "react";
import { Emblem, LEVEL_EMBLEM } from "@/components/brand/Emblem";
import { CrossIcon } from "@/components/ui/icons";
import { buttonPrimary } from "@/components/ui/layout";
import { api } from "@/lib/api/client";
import { celebrate } from "@/lib/celebrate";

function formatCountdown(msLeft: number): string {
  const clamped = Math.max(0, Math.floor(msLeft / 1000));
  const h = Math.floor(clamped / 3600);
  const m = Math.floor((clamped % 3600) / 60);
  const s = clamped % 60;
  return [h, m, s].map((v) => String(v).padStart(2, "0")).join(":");
}

/**
 * Shown once after auto-join automatically places a Legend onto the next
 * board (once 4 Sparks gifted them), displaying the live gift countdown.
 */
export function AutoJoinedCountdownModal({
  notificationId,
  fromBoard,
  targetBoard,
  targetLevel,
  targetGroupId,
  giftDeadlineAt,
}: {
  notificationId: string;
  fromBoard: string;
  targetBoard: string;
  targetLevel: string;
  targetGroupId?: string | null;
  giftDeadlineAt?: string | null;
}) {
  const router = useRouter();
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const [busy, setBusy] = useState(false);
  const [dismissed, setDismissed] = useState(false);
  const [nowMs, setNowMs] = useState<number>(() => Date.now());
  const markedRef = useRef(false);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog || dismissed) return;
    if (!dialog.open) {
      dialog.showModal();
      void celebrate();
    }
  }, [dismissed]);

  useEffect(() => {
    if (!giftDeadlineAt || dismissed) return;
    const id = window.setInterval(() => setNowMs(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, [giftDeadlineAt, dismissed]);

  const deadlineMs = giftDeadlineAt ? new Date(giftDeadlineAt).getTime() : null;
  const msLeft = deadlineMs !== null ? deadlineMs - nowMs : null;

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
      router.push(targetGroupId ? `/board?group=${targetGroupId}` : "/board");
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
          aria-label="Close notice"
          className="absolute top-3 right-3 grid size-10 place-items-center rounded-full text-muted hover:bg-panel-raised hover:text-fg"
        >
          <CrossIcon size={18} />
        </button>

        <div className="mx-auto mb-3 flex justify-center">
          <Emblem name={LEVEL_EMBLEM[targetLevel.toUpperCase()] ?? "ascend"} size={64} />
        </div>
        <h2 id={titleId} className="font-display text-2xl font-bold tracking-tight">
          Auto-joined {targetLevel}!
        </h2>

        {msLeft !== null ? (
          <p
            aria-live="polite"
            className="mx-auto mt-3 inline-flex items-center gap-2 rounded-full bg-gold/15 px-4 py-1.5 text-sm font-semibold text-fg tabular-nums ring-1 ring-gold/70"
          >
            <span>Gift countdown:</span>
            <span className="font-mono font-bold">{formatCountdown(msLeft)}</span>
          </p>
        ) : null}

        <p className="mt-3 text-sm leading-relaxed text-muted">
          4 Sparks gifted you on <span className="font-medium text-fg">{fromBoard}</span>, so your
          auto-join setting placed you on{" "}
          <span className="font-medium text-fg">{targetBoard}</span> ({targetLevel}) and recorded
          your gift to the new Legend. Complete your gift before the countdown ends.
        </p>

        <button
          type="button"
          autoFocus
          disabled={busy}
          onClick={() => void handleAction(true)}
          className={`${buttonPrimary} mt-6 w-full`}
        >
          {busy ? "Opening…" : `Open ${targetLevel} board`}
        </button>
      </motion.div>
    </dialog>
  );
}
