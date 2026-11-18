"use client";

import { Logo } from "@/components/brand/Logo";

/** Shown when a page fails unexpectedly. Offers a retry; never shows technical details to members. */
export default function ErrorPage({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-xl flex-col px-5 py-6">
      <Logo size={38} />
      <section role="alert" className="my-auto rounded-[2rem] bg-surface p-8 text-center ring-1 ring-declined">
        <h1 className="font-display text-3xl font-bold tracking-tight">Something went wrong</h1>
        <p className="mx-auto mt-2 max-w-sm text-muted">This page couldn’t be loaded. Try again; if it keeps happening, contact support.</p>
        <button type="button" onClick={reset} className="mt-6 inline-flex min-h-12 items-center justify-center rounded-full bg-navy px-7 font-semibold text-white hover:bg-navy-2">
          Try again
        </button>
      </section>
    </main>
  );
}
