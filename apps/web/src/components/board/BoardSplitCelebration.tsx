"use client";

import { motion } from "motion/react";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState } from "react";
import { Emblem, LEVEL_EMBLEM } from "@/components/brand/Emblem";
import { CrossIcon } from "@/components/ui/icons";
import { buttonPrimary } from "@/components/ui/layout";
import { api } from "@/lib/api/client";
import { celebrate } from "@/lib/celebrate";

type Props = {
  notificationId: string;
  oldBoard: string;
  newBoard: string;
  oldLevel: string;
  newLevel: string;
  newLevelCode: string;
  oldRole: string;
  newRole: string;
  branch: string;
};

/**
 * Animated celebration shown once to members whose side of the board just
 * split and moved up to the next level. Members on the other (unsplit) side
 * never receive this notification.
 */
export function BoardSplitCelebration({
  notificationId,
  oldBoard,
  newBoard,
  oldLevel,
  newLevel,
  newLevelCode,
  oldRole,
  newRole,
  branch,
}: Props) {
  const router = useRouter();
  const pathname = usePathname();
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const [busy, setBusy] = useState(false);
  const [dismissed, setDismissed] = useState(false);
  const markedRef = useRef(false);
  const isLeft = branch === "left";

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

  async function handleClose(navigateToBoard: boolean) {
    setBusy(true);
    await markRead();
    setBusy(false);
    setDismissed(true);
    ref.current?.close();
    if (navigateToBoard && pathname !== "/board") {
      router.push("/board");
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
        if (e.target === e.currentTarget) void handleClose(false);
      }}
      className="m-auto w-[calc(100%-2rem)] max-w-md rounded-2xl border border-gold/60 bg-panel p-0 text-fg shadow-2xl"
    >
      <motion.div
        initial={{ y: 24, opacity: 0, scale: 0.94 }}
        animate={{ y: 0, opacity: 1, scale: 1 }}
        transition={{ type: "spring", stiffness: 360, damping: 28 }}
        className="relative overflow-hidden p-6 text-center"
      >
        <button
          type="button"
          onClick={() => void handleClose(false)}
          aria-label="Close celebration"
          className="absolute top-3 right-3 grid size-10 place-items-center rounded-full text-muted hover:bg-panel-raised hover:text-fg"
        >
          <CrossIcon size={18} />
        </button>

        {/* Mini animated split illustration */}
        <div
          aria-hidden="true"
          className="mx-auto mt-2 mb-5 flex h-24 w-60 items-center justify-center gap-2"
        >
          <motion.div
            initial={{ x: 0, scale: 1 }}
            animate={isLeft ? { x: -16, scale: 1.06 } : { x: 0, opacity: 0.45 }}
            transition={{ delay: 0.25, type: "spring", stiffness: 220, damping: 20 }}
            className={`flex h-16 w-20 flex-col items-center justify-center rounded-xl border-2 text-[11px] font-semibold ${
              isLeft
                ? "border-gold bg-gold/20 text-fg shadow-[0_0_24px_rgba(231,193,111,0.35)]"
                : "border-line bg-surface text-muted"
            }`}
          >
            <span>Left</span>
            {isLeft ? <span className="text-[10px] font-bold text-accent">{newLevel}</span> : null}
          </motion.div>
          <motion.span
            initial={{ scale: 0.8 }}
            animate={{ scale: 1 }}
            transition={{ delay: 0.2 }}
            className="grid size-8 shrink-0 place-items-center rounded-full bg-navy text-[10px] font-bold text-gold ring-2 ring-gold/60"
          >
            L
          </motion.span>
          <motion.div
            initial={{ x: 0, scale: 1 }}
            animate={!isLeft ? { x: 16, scale: 1.06 } : { x: 0, opacity: 0.45 }}
            transition={{ delay: 0.25, type: "spring", stiffness: 220, damping: 20 }}
            className={`flex h-16 w-20 flex-col items-center justify-center rounded-xl border-2 text-[11px] font-semibold ${
              !isLeft
                ? "border-gold bg-gold/20 text-fg shadow-[0_0_24px_rgba(231,193,111,0.35)]"
                : "border-line bg-surface text-muted"
            }`}
          >
            <span>Right</span>
            {!isLeft ? <span className="text-[10px] font-bold text-accent">{newLevel}</span> : null}
          </motion.div>
        </div>

        <motion.div
          initial={{ scale: 0.6, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          transition={{ delay: 0.35, type: "spring", stiffness: 320, damping: 22 }}
          className="mx-auto mb-3 flex justify-center"
        >
          <Emblem name={LEVEL_EMBLEM[newLevelCode] ?? "ascend"} size={56} />
        </motion.div>

        <h2 id={titleId} className="font-display text-2xl font-bold tracking-tight">
          Your side of the board split!
        </h2>
        <p className="mt-2 inline-flex items-center gap-2 rounded-full bg-gold/15 px-3.5 py-1 text-sm font-semibold text-fg ring-1 ring-gold/70">
          <span>{oldRole}</span>
          <span aria-hidden="true">→</span>
          <span>{newRole}</span>
        </p>
        <p className="mt-3 text-sm leading-relaxed text-muted">
          Your {branch} side on <span className="font-medium text-fg">{oldBoard}</span> ({oldLevel}) filled up and moved to{" "}
          <span className="font-medium text-fg">{newBoard}</span> at the{" "}
          <span className="font-medium text-fg">{newLevel}</span> level.
        </p>

        <button
          type="button"
          autoFocus
          disabled={busy}
          onClick={() => void handleClose(true)}
          className={`${buttonPrimary} mt-6 w-full`}
        >
          {busy ? "Opening…" : "See my new board"}
        </button>
      </motion.div>
    </dialog>
  );
}
