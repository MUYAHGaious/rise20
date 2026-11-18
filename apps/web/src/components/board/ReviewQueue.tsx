"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import type { components } from "@/lib/api/schema";
import { api, errorMessage } from "@/lib/api/client";
import { Card, buttonPrimary, buttonSecondary, formatWhen, inputClass } from "@/components/ui/layout";
import { celebrate } from "@/lib/celebrate";

type Review = components["schemas"]["StatusReviewOut"];

/** Reviews this member is authorised to decide (PRD §8). Each decision is recorded with who, when and why. */
export function ReviewQueue({ items }: { items: Review[] }) {
  const router = useRouter();
  const [declining, setDeclining] = useState<string | null>(null);
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function decide(id: string, decision: "confirm" | "decline") {
    setBusy(true);
    setError(null);
    const { error: err } = await api.POST("/api/v1/status-reviews/{review_id}/decision", {
      params: { path: { review_id: id } },
      body: { decision, reason: decision === "confirm" ? null : reason },
    });
    setBusy(false);
    if (err) {
      setError(errorMessage(err));
      return;
    }
    if (decision === "confirm") void celebrate();
    setDeclining(null);
    setReason("");
    router.refresh();
  }

  return (
    <Card title="Reviews waiting for you" className="mt-6">
      {error ? (
        <p role="alert" className="mb-3 rounded-2xl bg-declined/10 px-4 py-3 text-sm font-medium text-declined-text ring-1 ring-declined">
          {error}
        </p>
      ) : null}
      <ul className="grid gap-3">
        {items.map((r) => (
          <li key={r.id} className="border-b border-line py-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="font-semibold">
                  {r.review_type.name}: {r.member.display_name}
                </p>
                <p className="text-sm text-muted">
                  Seat {r.seat_index} · opened {formatWhen(r.created_at)}
                </p>
              </div>
              <div className="flex gap-2">
                <button type="button" disabled={busy} onClick={() => decide(r.id, "confirm")} className={buttonPrimary}>
                  Confirm
                </button>
                <button type="button" disabled={busy} onClick={() => setDeclining(declining === r.id ? null : r.id)} className={buttonSecondary}>
                  Decline
                </button>
              </div>
            </div>
            {declining === r.id ? (
              <form
                className="mt-3 grid gap-2"
                onSubmit={(e) => {
                  e.preventDefault();
                  void decide(r.id, "decline");
                }}
              >
                <label htmlFor={`reason-${r.id}`} className="text-sm font-medium">
                  Reason (the member will see this)
                </label>
                <textarea id={`reason-${r.id}`} required minLength={3} maxLength={500} rows={2} value={reason} onChange={(e) => setReason(e.target.value)} className={`${inputClass} py-3`} />
                <button type="submit" disabled={busy || reason.trim().length < 3} className={`${buttonSecondary} justify-self-start`}>
                  Decline with this reason
                </button>
              </form>
            ) : null}
          </li>
        ))}
      </ul>
    </Card>
  );
}
