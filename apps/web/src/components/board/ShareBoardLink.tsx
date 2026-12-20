"use client";

import { useState } from "react";
import { CheckIcon, InviteIcon } from "@/components/ui/icons";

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
      className="inline-flex min-h-11 items-center gap-2 rounded-full bg-navy px-5 text-sm font-semibold text-white shadow-sm transition-opacity hover:opacity-90"
    >
      {copied ? <CheckIcon size={16} /> : <InviteIcon size={16} />}
      {copied ? "Link copied" : "Share board"}
    </button>
  );
}
