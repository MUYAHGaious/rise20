"use client";

import { motion } from "motion/react";
import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState } from "react";
import { Emblem, LEVEL_EMBLEM } from "@/components/brand/Emblem";
import { CrossIcon } from "@/components/ui/icons";
import { buttonPrimary } from "@/components/ui/layout";
import { api, errorMessage } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { celebrate } from "@/lib/celebrate";

type BoardUpgradeOffer = components["schemas"]["BoardUpgradeOfferOut"];

function formatCountdown(msLeft: number): string {
  const clamped = Math.max(0, Math.floor(msLeft / 1000));
  const h = Math.floor(clamped / 3600);
  const m = Math.floor((clamped % 3600) / 60);
  const s = clamped % 60;
  return [h, m, s].map((v) => String(v).padStart(2, "0")).join(":");
}

/**
 * Compulsory popup shown on a Legend's account as soon as 4+ Sparks have
 * gifted them, unlocking the next level board with a 24-hour countdown.
 * If the deadline runs out, account ownership transfers to the system.
 */
export function BoardUpgradeOfferModal({
  offer,
  onDismiss,
}: {
  offer: BoardUpgradeOffer;
  onDismiss?: () => void;
}) {
  const router = useRouter();
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  const [enableAutoJoin, setEnableAutoJoin] = useState(false);
  const [nowMs, setNowMs] = useState<number>(() => Date.now());

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog || done) return;
    if (!dialog.open) dialog.showModal();
  }, [done]);

  useEffect(() => {
    if (!offer.expires_at || done) return;
    const id = window.setInterval(() => setNowMs(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, [offer.expires_at, done]);

  const expiresMs = offer.expires_at ? new Date(offer.expires_at).getTime() : null;
  const msLeft = expiresMs !== null ? expiresMs - nowMs : null;
  const urgent = msLeft !== null && msLeft <= 2 * 60 * 60 * 1000;

  async function join() {
    setBusy(true);
    setError(null);
    const { data, error: err } = await api.POST("/api/v1/board-upgrades/{offer_id}/decision", {
      params: { path: { offer_id: offer.id } },
      body: { decision: "accept" },
    });
    if (err) {
      setBusy(false);
      setError(errorMessage(err));
      return;
    }
    if (enableAutoJoin) {
      await api.PATCH("/api/v1/me", { body: { auto_join_next_board: true } });
    }
    setBusy(false);
    setDone(true);
    ref.current?.close();
    void celebrate();
    const targetId = data?.target_board.id ?? offer.target_board.id;
    router.push(`/board?group=${targetId}`);
    router.refresh();
  }

  function dismissForNow() {
    ref.current?.close();
    setDone(true);
    onDismiss?.();
  }

  if (done) return null;

  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onCancel={(e) => {
        if (onDismiss) {
          e.preventDefault();
          dismissForNow();
        } else {
          e.preventDefault();
        }
      }}
      className="m-auto w-[calc(100%-2rem)] max-w-md rounded-2xl border border-gold/60 bg-panel p-0 text-fg shadow-2xl"
    >
      <motion.div
        initial={{ y: 24, opacity: 0, scale: 0.94 }}
        animate={{ y: 0, opacity: 1, scale: 1 }}
        transition={{ type: "spring", stiffness: 360, damping: 28 }}
        className="relative p-6 text-center"
      >
        {onDismiss ? (
          <button
            type="button"
            onClick={dismissForNow}
            aria-label="Close for now — countdown keeps running"
            className="absolute top-3 right-3 grid size-10 place-items-center rounded-full text-muted hover:bg-panel-raised hover:text-fg"
          >
            <CrossIcon size={18} />
          </button>
        ) : null}
        <div className="mx-auto mb-3 flex justify-center">
          <Emblem name={LEVEL_EMBLEM[offer.target_board.level.code] ?? "star"} size={64} />
        </div>
        <h2 id={titleId} className="font-display text-2xl font-bold tracking-tight">
          {offer.target_board.level.display_name} board unlocked!
        </h2>

        {msLeft !== null ? (
          <p
            aria-live="polite"
            className={`mx-auto mt-3 inline-flex items-center gap-2 rounded-full px-4 py-1.5 text-sm font-semibold tabular-nums ring-1 ${
              urgent
                ? "bg-declined/15 text-declined-text ring-declined"
                : "bg-gold/15 text-fg ring-gold/70"
            }`}
          >
            <span>Time left to join:</span>
            <span className="font-mono font-bold">{formatCountdown(msLeft)}</span>
          </p>
        ) : null}

        <p className="mt-3 text-sm leading-relaxed text-muted">
          4+ Sparks have gifted you on{" "}
          <span className="font-medium text-fg">{offer.from_board_name}</span>, unlocking{" "}
          <span className="font-medium text-fg">{offer.target_board.name}</span> (
          <span className="font-medium text-fg">{offer.target_board.level.display_name}</span>{" "}
          level). You stay Legend on{" "}
          <span className="font-medium text-fg">{offer.from_board_name}</span> until your remaining
          4 Sparks finish — joining automatically gifts the{" "}
          {offer.target_board.level.display_name} Legend and places you as a Spark.
        </p>

        <p className="mt-3 rounded-xl bg-declined/10 px-3.5 py-2 text-xs font-medium text-declined-text ring-1 ring-declined/50">
          Join within 24 hours — if the countdown runs out, your account will be taken over by the
          system.
        </p>

        <label className="mt-4 flex cursor-pointer items-center justify-center gap-2 text-sm text-muted">
          <input
            type="checkbox"
            checked={enableAutoJoin}
            onChange={(e) => setEnableAutoJoin(e.target.checked)}
            className="size-4 accent-gold"
          />
          <span>Enable auto-join for future levels</span>
        </label>

        {error ? (
          <p
            role="alert"
            className="mt-4 rounded-xl bg-declined/10 px-4 py-2.5 text-sm font-medium text-declined-text ring-1 ring-declined"
          >
            {error}
          </p>
        ) : null}

        <button
          type="button"
          autoFocus
          disabled={busy}
          onClick={() => void join()}
          className={`${buttonPrimary} mt-5 w-full`}
        >
          {busy
            ? "Joining & gifting…"
            : `Join & gift Legend (${offer.target_board.level.display_name})`}
        </button>
      </motion.div>
    </dialog>
  );
}
