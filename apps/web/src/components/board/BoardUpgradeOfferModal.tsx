"use client";

import { motion } from "motion/react";
import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState } from "react";
import { Emblem, LEVEL_EMBLEM } from "@/components/brand/Emblem";
import { buttonPrimary } from "@/components/ui/layout";
import { api, errorMessage } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { celebrate } from "@/lib/celebrate";

type BoardUpgradeOffer = components["schemas"]["BoardUpgradeOfferOut"];

/**
 * Compulsory popup shown on a Legend's account as soon as 4+ Sparks have
 * gifted them, unlocking the next level board. There is no decline option:
 * joining automatically records their gift to the new board's Legend while
 * keeping them active on their previous board until all 8 Sparks complete.
 */
export function BoardUpgradeOfferModal({ offer }: { offer: BoardUpgradeOffer }) {
  const router = useRouter();
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog || done) return;
    if (!dialog.open) dialog.showModal();
  }, [done]);

  async function join() {
    setBusy(true);
    setError(null);
    const { data, error: err } = await api.POST("/api/v1/board-upgrades/{offer_id}/decision", {
      params: { path: { offer_id: offer.id } },
      body: { decision: "accept" },
    });
    setBusy(false);
    if (err) {
      setError(errorMessage(err));
      return;
    }
    setDone(true);
    ref.current?.close();
    void celebrate();
    const targetId = data?.target_board.id ?? offer.target_board.id;
    router.push(`/board?group=${targetId}`);
    router.refresh();
  }

  if (done) return null;

  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onCancel={(e) => e.preventDefault()}
      className="m-auto w-[calc(100%-2rem)] max-w-md rounded-2xl border border-gold/60 bg-panel p-0 text-fg shadow-2xl"
    >
      <motion.div
        initial={{ y: 24, opacity: 0, scale: 0.94 }}
        animate={{ y: 0, opacity: 1, scale: 1 }}
        transition={{ type: "spring", stiffness: 360, damping: 28 }}
        className="p-6 text-center"
      >
        <div className="mx-auto mb-3 flex justify-center">
          <Emblem name={LEVEL_EMBLEM[offer.target_board.level.code] ?? "star"} size={64} />
        </div>
        <h2 id={titleId} className="font-display text-2xl font-bold tracking-tight">
          {offer.target_board.level.display_name} board unlocked!
        </h2>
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
          className={`${buttonPrimary} mt-6 w-full`}
        >
          {busy
            ? "Joining & gifting…"
            : `Join & gift Legend (${offer.target_board.level.display_name})`}
        </button>
      </motion.div>
    </dialog>
  );
}
