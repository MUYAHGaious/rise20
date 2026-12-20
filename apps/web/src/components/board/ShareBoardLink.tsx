"use client";

import { useState } from "react";

/** Copies the public share link for this board; works without a session on the other end. */
export function ShareBoardLink({ groupId }: { groupId: string }) {
  const [copied, setCopied] = useState(false);

  async function copy() {
    const url = `${window.location.origin}/board/${groupId}`;
    try {
      await navigator.clipboard.writeText(url);
    } catch {
      // Older WebViews: fall back to a hidden textarea.
      const ta = document.createElement("textarea");
      ta.value = url;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
    }
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <button
      type="button"
      onClick={copy}
      className="inline-flex min-h-11 items-center gap-2 rounded-full px-4 text-sm font-semibold ring-1 ring-line text-muted transition-colors hover:text-fg"
    >
      {copied ? "Link copied" : "Share board"}
    </button>
  );
}
