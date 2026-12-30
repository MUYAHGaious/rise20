"use client";

import { SignOut } from "@phosphor-icons/react";
import { useState } from "react";
import { api } from "@/lib/api/client";

export function SignOutButton({ compact = false, className = "" }: { compact?: boolean; className?: string }) {
  const [busy, setBusy] = useState(false);
  return (
    <button
      type="button"
      disabled={busy}
      onClick={async () => {
        setBusy(true);
        await api.POST("/api/v1/auth/logout");
        // Hard reload clears all Next.js client Router Cache so Back / `/` never shows stale signed-in state.
        window.location.assign("/sign-in");
      }}
      aria-label={compact ? "Sign out" : undefined}
      title={compact ? "Sign out" : undefined}
      className={`inline-flex min-h-11 items-center gap-2 rounded-full px-3 text-sm font-medium text-muted hover:bg-ink hover:text-fg disabled:opacity-60 ${className}`}
    >
      <SignOut size={20} weight="duotone" aria-hidden />
      {compact ? null : "Sign out"}
    </button>
  );
}
