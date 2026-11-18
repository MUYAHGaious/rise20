"use client";

import { useState } from "react";
import { api } from "@/lib/api/client";

export function VerifyAudit() {
  const [state, setState] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  return (
    <div className="flex flex-wrap items-center gap-3">
      {state ? (
        <p role="status" className={`text-sm font-medium ${state.ok ? "text-success" : "text-declined-text"}`}>
          {state.text}
        </p>
      ) : null}
      <button
        type="button"
        disabled={busy}
        onClick={async () => {
          setBusy(true);
          const { data } = await api.GET("/api/v1/admin/audit-logs/verify");
          setBusy(false);
          if (!data) setState({ ok: false, text: "Couldn’t run the check. Try again." });
          else if (data.intact) setState({ ok: true, text: `All ${data.rows_checked} entries check out.` });
          else setState({ ok: false, text: `Entry ${data.first_broken_seq ?? "?"} has been altered. Investigate before anything else.` });
        }}
        className="inline-flex min-h-11 items-center rounded-full border border-line-strong px-5 text-sm font-semibold hover:bg-ink disabled:opacity-60"
      >
        {busy ? "Checking…" : "Check the log"}
      </button>
    </div>
  );
}
