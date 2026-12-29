"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { buttonPrimary, buttonSecondary } from "@/components/ui/layout";
import { api, errorMessage } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

type Gift = components["schemas"]["GiftOut"];

function money(cents: number): string {
  return `$${(cents / 100).toFixed(cents % 100 === 0 ? 0 : 2)}`;
}

const STATUS_LABEL: Record<Gift["status"], string> = {
  pending: "Awaiting confirmation",
  confirmed: "Confirmed",
  disputed: "Disputed",
  resolved: "Resolved",
};

/**
 * The gift ledger for the member's board (brief §7): Sparks record a gift to
 * the Legend, the Legend confirms receipt, either party disputes, staff resolve.
 */
export function GiftLedger({
  gifts,
  group,
  myId,
  isLegend,
  isSpark,
  isStaff,
}: {
  gifts: Gift[];
  group: string;
  myId: string;
  isLegend: boolean;
  isSpark: boolean;
  isStaff: boolean;
}) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [disputing, setDisputing] = useState<string | null>(null);
  const [reason, setReason] = useState("");

  async function run(action: () => Promise<{ error?: unknown }>, okMessage?: string) {
    setBusy(true);
    setError(null);
    setNotice(null);
    const { error: err } = await action();
    setBusy(false);
    if (err) setError(errorMessage(err));
    else {
      if (okMessage) setNotice(okMessage);
      router.refresh();
    }
  }

  const send = () =>
    run(
      () => api.POST("/api/v1/gifts", { body: { group_id: group } }),
      "Legend alerted! Once they confirm receipt, everything updates automatically.",
    );
  const remind = (id: string) =>
    run(
      () =>
        api.POST("/api/v1/gifts/{gift_id}/remind", {
          params: { path: { gift_id: id } },
        }),
      "Legend alerted! Once they confirm receipt, everything updates automatically.",
    );
  const confirm = (id: string) =>
    run(() => api.POST("/api/v1/gifts/{gift_id}/confirm", { params: { path: { gift_id: id } } }));
  const dispute = (id: string) =>
    run(() =>
      api.POST("/api/v1/gifts/{gift_id}/dispute", {
        params: { path: { gift_id: id } },
        body: { reason },
      }).then((r) => {
        setDisputing(null);
        setReason("");
        return r;
      }),
    );
  const resolve = (id: string) =>
    run(() =>
      api.POST("/api/v1/gifts/{gift_id}/resolve", {
        params: { path: { gift_id: id } },
        body: { note: reason },
      }).then((r) => {
        setDisputing(null);
        setReason("");
        return r;
      }),
    );

  const openGift = gifts.find((g) => g.giver.member_id === myId && g.status === "pending");

  return (
    <section className="mt-6" aria-label="Gifts">
      <div className="flex items-center justify-between gap-3">
        <h2 className="font-display text-lg font-semibold tracking-tight">Gifts</h2>
        {isSpark ? (
          <button
            type="button"
            disabled={busy}
            onClick={() => void (openGift ? remind(openGift.id) : send())}
            className={buttonPrimary}
          >
            {openGift ? "Gifted · Alert Legend" : "Gifted"}
          </button>
        ) : null}
      </div>
      {notice ? (
        <p role="status" className="mt-2 rounded-2xl bg-success/10 px-4 py-3 text-sm font-medium text-success">
          {notice}
        </p>
      ) : null}
      {error ? (
        <p role="alert" className="mt-2 rounded-2xl bg-declined/10 px-4 py-3 text-sm font-medium text-declined-text ring-1 ring-declined">
          {error}
        </p>
      ) : null}
      {gifts.length === 0 ? (
        <p className="mt-2 text-sm text-muted">
          No gifts on this board yet. Sparks give the Legend the entry gift when they join.
        </p>
      ) : (
        <ul className="mt-3 grid gap-2">
          {gifts.map((g) => (
            <li key={g.id} className="rounded-2xl border border-line px-4 py-3">
              <div className="flex items-center justify-between gap-3">
                <div className="min-w-0">
                  <p className="truncate font-medium">
                    {g.giver.display_name} → {g.recipient.display_name}
                    <span className="ml-2 font-semibold text-accent">{money(g.amount)}</span>
                  </p>
                  <p className="text-sm text-muted">
                    {STATUS_LABEL[g.status]}
                    {g.dispute_reason ? ` · ${g.dispute_reason}` : ""}
                    {g.resolution_note ? ` · ${g.resolution_note}` : ""}
                  </p>
                </div>
                <div className="flex shrink-0 gap-2">
                  {g.status === "pending" && isLegend ? (
                    <button type="button" disabled={busy} onClick={() => void confirm(g.id)} className={buttonPrimary}>
                      Confirm
                    </button>
                  ) : null}
                  {g.status !== "resolved" &&
                  (g.giver.member_id === myId || g.recipient.member_id === myId) ? (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => {
                        setDisputing(disputing === g.id ? null : g.id);
                        setReason("");
                      }}
                      className={buttonSecondary}
                    >
                      Dispute
                    </button>
                  ) : null}
                  {g.status === "disputed" && isStaff ? (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => {
                        setDisputing(disputing === g.id ? null : g.id);
                        setReason("");
                      }}
                      className={buttonSecondary}
                    >
                      Resolve
                    </button>
                  ) : null}
                </div>
              </div>
              {disputing === g.id ? (
                <form
                  className="mt-2 flex gap-2"
                  onSubmit={(e) => {
                    e.preventDefault();
                    void (g.status === "disputed" ? resolve(g.id) : dispute(g.id));
                  }}
                >
                  <input
                    value={reason}
                    onChange={(e) => setReason(e.target.value)}
                    placeholder={g.status === "disputed" ? "How was it resolved?" : "Why do you dispute this?"}
                    className="min-w-0 flex-1 rounded-xl border border-line bg-transparent px-3 py-2 text-sm"
                  />
                  <button type="submit" disabled={busy || reason.trim().length < 3} className={buttonPrimary}>
                    {g.status === "disputed" ? "Resolve" : "Submit"}
                  </button>
                </form>
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
