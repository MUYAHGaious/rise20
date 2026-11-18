import type { ReactNode } from "react";

export function PageHeader({ title, intro, action }: { title: string; intro?: ReactNode; action?: ReactNode }) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="font-display text-[1.75rem] leading-tight font-semibold tracking-tight text-fg sm:text-4xl">{title}</h1>
        {intro ? <p className="mt-1 max-w-prose text-muted">{intro}</p> : null}
      </div>
      {action}
    </header>
  );
}

export function Card({
  title,
  children,
  className = "",
  headingLevel = 2,
}: {
  title?: string;
  children: ReactNode;
  className?: string;
  headingLevel?: 2 | 3;
}) {
  const Heading = headingLevel === 2 ? "h2" : "h3";
  return (
    <section className={`rounded-card bg-surface p-5 shadow-[0_10px_30px_-20px_rgb(16_27_48/0.35)] ring-1 ring-navy/5 ${className}`}>
      {title ? <Heading className="mb-4 font-display text-lg font-semibold tracking-tight text-fg">{title}</Heading> : null}
      {children}
    </section>
  );
}

export const buttonPrimary =
  "inline-flex min-h-12 items-center justify-center gap-2 rounded-full bg-navy px-6 font-semibold text-white hover:bg-navy-2 disabled:opacity-60";
export const buttonSecondary =
  "inline-flex min-h-12 items-center justify-center gap-2 rounded-full border border-line-strong px-6 font-semibold text-fg hover:bg-panel-raised";
export const inputClass =
  "block min-h-12 w-full rounded-xl border border-line-strong bg-surface px-3.5 text-base text-fg placeholder:text-muted/70 aria-[invalid=true]:border-declined";
export const labelClass = "mb-1.5 block text-sm font-medium text-fg";
export const hintClass = "mt-1.5 text-sm text-muted";

export function formatWhen(iso: string): string {
  return new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "Africa/Douala",
  }).format(new Date(iso));
}
