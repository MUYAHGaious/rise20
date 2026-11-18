import Link from "next/link";
import type { ReactNode } from "react";
import { BoardArt } from "@/components/brand/BoardArt";
import { Logo } from "@/components/brand/Logo";
import { LocaleSwitch } from "@/components/ui/LocaleSwitch";
import { PrototypeBanner } from "@/components/ui/PrototypeBanner";
import { ThemeToggle } from "@/components/ui/ThemeToggle";
import { useTranslations } from "next-intl";

/** Sign-in and registration frame: a navy brand panel beside (or above, on phones) the form. */
export function AuthFrame({
  title,
  intro,
  children,
  footer,
  panelTitle,
  panelText,
}: {
  title: string;
  intro: string;
  children: ReactNode;
  footer: ReactNode;
  panelTitle: string;
  panelText: string;
}) {
  const t = useTranslations("common");
  return (
    <>
      <PrototypeBanner />
      <main className="mx-auto grid min-h-[calc(100dvh-2rem)] w-full max-w-5xl content-start gap-5 px-5 py-5 lg:grid-cols-[1fr_1.05fr] lg:content-center lg:gap-8 lg:py-10">
        <aside className="gold-card relative flex flex-col overflow-hidden rounded-[1.75rem] p-6 lg:min-h-[36rem] lg:p-10">
          <div className="flex items-center justify-between gap-3">
            <Link href="/prototype" className="w-fit">
              <Logo size={38} onDark />
            </Link>
            <div className="flex items-center gap-2">
              <LocaleSwitch onDark />
              <ThemeToggle onDark labels={{ toDark: t("themeToDark"), toLight: t("themeToLight") }} />
            </div>
          </div>
          <div className="mt-5 lg:mt-12">
            <p className="font-display text-2xl leading-tight font-bold tracking-tight lg:text-4xl">{panelTitle}</p>
            <p className="mt-2 max-w-sm text-white/80">{panelText}</p>
          </div>
          <BoardArt className="mt-auto hidden w-full pt-10 lg:block" />
        </aside>

        <section className="rounded-[1.75rem] bg-surface p-6 shadow-[0_10px_30px_-20px_rgb(16_27_48/0.35)] ring-1 ring-navy/5 sm:p-8 lg:self-center">
          <h1 className="font-display text-3xl font-bold tracking-tight">{title}</h1>
          <p className="mt-1 mb-6 text-muted">{intro}</p>
          {children}
          <p className="mt-6 border-t border-line pt-5 text-center text-muted">{footer}</p>
        </section>
      </main>
    </>
  );
}
