import Link from "next/link";
import type { ReactNode } from "react";
import { Logo } from "@/components/brand/Logo";
import { PrototypeBanner } from "@/components/ui/PrototypeBanner";

export function AuthFrame({ title, intro, children, footer }: { title: string; intro: string; children: ReactNode; footer: ReactNode }) {
  return (
    <>
      <PrototypeBanner />
      <main className="mx-auto flex min-h-[calc(100dvh-2rem)] max-w-md flex-col px-4 py-8">
        <Link href="/prototype" aria-label="RISE 20 home" className="w-fit">
          <Logo size={40} />
        </Link>
        <div className="mt-8 rounded-card border border-line bg-panel p-5 sm:p-6">
          <h1 className="font-display text-3xl font-semibold">{title}</h1>
          <p className="mt-1 mb-6 text-muted">{intro}</p>
          {children}
        </div>
        <p className="mt-6 text-center text-muted">{footer}</p>
      </main>
    </>
  );
}
