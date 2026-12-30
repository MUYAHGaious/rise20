import type { ReactNode } from "react";
import { Emblem, type EmblemName } from "@/components/brand/Emblem";
import { LottiePlayer } from "@/components/ui/LottiePlayer";

/** Shown when a screen has nothing to list yet, or failed to load. Says what happened and what to do next. */
export function EmptyState({
  emblem,
  lottie = "constellation",
  title,
  text,
  action,
  tone = "empty",
}: {
  emblem: EmblemName;
  lottie?: "constellation" | "welcome" | "medal" | "trophy" | "isometric-blocks" | "dollar-chest";
  title: string;
  text: string;
  action?: ReactNode;
  tone?: "empty" | "error";
}) {
  return (
    <div
      role={tone === "error" ? "alert" : undefined}
      className="flex flex-col items-center px-6 py-16 text-center"
    >
      {tone === "error" ? (
        <Emblem name={emblem} size={64} />
      ) : (
        <LottiePlayer
          name={lottie}
          loop={lottie === "constellation" || lottie === "isometric-blocks"}
          className="size-28"
        />
      )}
      <h2 className="mt-3 font-display text-xl font-semibold tracking-tight">{title}</h2>
      <p className="mt-1.5 max-w-sm text-muted">{text}</p>
      {action ? <div className="mt-6">{action}</div> : null}
    </div>
  );
}

/** Placeholder block shown where a skeleton is still desired. */
export function Skeleton({ className = "" }: { className?: string }) {
  return <div aria-hidden="true" className={`skeleton rounded-md bg-ink ${className}`} />;
}
