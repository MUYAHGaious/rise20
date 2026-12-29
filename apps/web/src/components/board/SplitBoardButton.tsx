"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { api, errorMessage } from "@/lib/api/client";
import { buttonPrimary } from "@/components/ui/layout";
import { celebrate } from "@/lib/celebrate";

/**
 * Staff-only control that splits any full side (or both sides) into successor
 * board(s) at the next level. Each side also splits on its own as soon as its
 * 4 Sparks are confirmed; this is the manual path for staff (PRD §10, §24).
 */
export function SplitBoardButton({ groupId }: { groupId: string }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function split() {
    setBusy(true);
    setError(null);
    const { error: err } = await api.POST("/api/v1/groups/{group_id}/split", {
      params: { path: { group_id: groupId } },
    });
    setBusy(false);
    if (err) {
      setError(errorMessage(err));
      return;
    }
    void celebrate();
    router.refresh();
  }

  return (
    <div className="mt-4">
      {error ? (
        <p role="alert" className="mb-2 rounded-2xl bg-declined/10 px-4 py-3 text-sm font-medium text-declined-text ring-1 ring-declined">
          {error}
        </p>
      ) : null}
      <button type="button" disabled={busy} onClick={() => void split()} className={buttonPrimary}>
        {busy ? "Splitting…" : "Split board"}
      </button>
    </div>
  );
}
