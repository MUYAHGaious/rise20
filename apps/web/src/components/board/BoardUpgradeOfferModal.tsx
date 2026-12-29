"use client";

import { motion } from "motion/react";
import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState } from "react";
import { Emblem, LEVEL_EMBLEM } from "@/components/brand/Emblem";
import { buttonPrimary, buttonSecondary } from "@/components/ui/layout";
import { api, errorMessage } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { celebrate } from "@/lib/celebrate";

type BoardUpgradeOffer = components["schemas"]["BoardUpgradeOfferOut"];

/**
 * Shown on a completed Legend's account once both sides of their board have
 * split, asking whether they accept joining the next upgraded board.
 */
export function BoardUpgradeOfferModal({ offer }: { offer: BoardUpgradeOffer }) {
  const router = useRouter();
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const [busy, setBusy] = useState<"accept" | "decline" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog || done) return;
    if (!dialog.open) dialog.showModal();
  }, [done]);

  async function decide(decision: "accept" | "decline") {
    setBusy(decision);
    setError(null);
    const { error: err } = await api.POST("/api/v1/board-upgrades/{offer_id}/decision", {
      params: { path: { offer_id: offer.id } },
      body: { decision },
    });
    setBusy(null);
    if (err) {
      setError(errorMessage(err));
      return;
    }
    setDone(true);
    ref.current?.close();
    if (decision === "accept") {
      void celebrate();
      router.push("/board");
    }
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
          Join the next upgraded board?
        </h2>
        <p className="mt-3 text-sm leading-relaxed text-muted">
          You completed <span className="font-medium text-fg">{offer.from_board_name}</span> as
          Legend! Would you like to accept and join{" "}
          <span className="font-medium text-fg">{offer.target_board.name}</span> at the{" "}
          <span className="font-medium text-fg">{offer.target_board.level.display_name}</span>{" "}
          level?
        </p>

        {error ? (
          <p
            role="alert"
            className="mt-4 rounded-xl bg-declined/10 px-4 py-2.5 text-sm font-medium text-declined-text ring-1 ring-declined"
          >
            {error}
          </p>
        ) : null}

        <div className="mt-6 grid gap-2.5">
          <button
            type="button"
            autoFocus
            disabled={busy !== null}
            onClick={() => void decide("accept")}
            className={`${buttonPrimary} w-full`}
          >
            {busy === "accept"
              ? "Joining…"
              : `Accept & join ${offer.target_board.level.display_name}`}
          </button>
          <button
            type="button"
            disabled={busy !== null}
            onClick={() => void decide("decline")}
            className={`${buttonSecondary} w-full`}
          >
            {busy === "decline" ? "Declining…" : "Decline"}
          </button>
        </div>
      </motion.div>
    </dialog>
  );
}
