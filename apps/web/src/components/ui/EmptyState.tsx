import type { ReactNode } from "react";
import { Emblem, type EmblemName } from "@/components/brand/Emblem";

/** Shown when a screen has nothing to list yet, or failed to load. Says what happened and what to do next. */
export function EmptyState({
  emblem,
  title,
  text,
  action,
  tone = "empty",
}: {
  emblem: EmblemName;
  title: string;
  text: string;
  action?: ReactNode;
  tone?: "empty" | "error";
}) {
  return (
    <div
      role={tone === "error" ? "alert" : undefined}
      className={`flex flex-col items-center rounded-[1.5rem] bg-surface px-6 py-10 text-center ring-1 ${tone === "error" ? "ring-declined" : "ring-navy/5"}`}
    >
      <Emblem name={emblem} size={64} dim={tone === "empty"} />
      <h2 className="mt-4 font-display text-xl font-semibold tracking-tight">{title}</h2>
      <p className="mt-1 max-w-sm text-muted">{text}</p>
      {action ? <div className="mt-5">{action}</div> : null}
    </div>
  );
}

/** Grey placeholder blocks shown while a screen loads. */
export function Skeleton({ className = "" }: { className?: string }) {
  return <div aria-hidden="true" className={`skeleton rounded-2xl bg-ink ${className}`} />;
}
