/* eslint-disable @next/next/no-img-element */
import Link from "next/link";
import type { ReactNode } from "react";
import { Logo } from "@/components/brand/Logo";
import { LocaleSwitch } from "@/components/ui/LocaleSwitch";
import { ThemeToggle } from "@/components/ui/ThemeToggle";
import { useTranslations } from "next-intl";

/**
 * Sign-in and registration: clean editorial split screen. Minimal form on the
 * left; full-bleed community photography with dark scrim on the right.
 */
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
    <div className="grid min-h-dvh lg:grid-cols-2">
      <main className="flex flex-col bg-[var(--page)] px-5 py-5 sm:px-10 lg:px-16">
        <header className="flex items-center justify-between gap-3">
          <Link href="/" className="w-fit">
            <Logo size={34} />
          </Link>
          <div className="flex items-center gap-2">
            <LocaleSwitch />
            <ThemeToggle labels={{ toDark: t("themeToDark"), toLight: t("themeToLight") }} />
          </div>
        </header>
        <div className="mx-auto my-auto w-full max-w-sm py-10">
          <h1 className="text-center font-display text-3xl font-bold tracking-tight">{title}</h1>
          <p className="mt-1.5 mb-8 text-center text-muted">{intro}</p>
          {children}
          <p className="mt-8 text-center text-muted">{footer}</p>
          <p className="mt-4 text-center text-sm text-muted">
            Having trouble with your account?{" "}
            <Link href="/support" className="font-semibold text-accent underline-offset-4 hover:underline">
              Contact support
            </Link>
          </p>
        </div>
      </main>

      <aside className="relative hidden overflow-hidden bg-navy lg:flex lg:flex-col lg:justify-end">
        <img
          src="/images/community-warmth.webp"
          alt="Members of the RISE 20 community smiling together"
          className="absolute inset-0 h-full w-full object-cover object-center"
        />
        <div className="absolute inset-0 bg-[#070c17]/52" />
        <div className="relative z-10 p-12 text-white xl:p-16">
          <p className="text-xs font-semibold tracking-[0.2em] text-gold-soft uppercase">RISE 20</p>
          <p className="mt-3 max-w-md font-display text-3xl leading-tight font-bold tracking-tight xl:text-4xl">
            {panelTitle}
          </p>
          <p className="mt-3 max-w-md text-lg text-white/80">{panelText}</p>
        </div>
      </aside>
    </div>
  );
}
