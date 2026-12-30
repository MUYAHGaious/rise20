import Link from "next/link";
import type { ReactNode } from "react";
import { BoardArt } from "@/components/brand/BoardArt";
import { Logo } from "@/components/brand/Logo";
import { LocaleSwitch } from "@/components/ui/LocaleSwitch";
import { ThemeToggle } from "@/components/ui/ThemeToggle";
import { useTranslations } from "next-intl";

/**
 * Sign-in and registration: a split screen. The form sits directly on the page
 * on the left; a flat navy panel with the board drawing fills the right half
 * on wide screens and is left out on phones.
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
      <main className="flex flex-col px-5 py-5 sm:px-10 lg:px-16">
        <header className="flex items-center justify-between gap-3">
          <Link href="/" className="w-fit">
            <Logo size={36} />
          </Link>
          <div className="flex items-center gap-2">
            <LocaleSwitch />
            <ThemeToggle labels={{ toDark: t("themeToDark"), toLight: t("themeToLight") }} />
          </div>
        </header>
        <div className="mx-auto my-auto w-full max-w-sm py-10">
          <h1 className="text-center font-display text-3xl font-bold tracking-tight">{title}</h1>
          <p className="mt-1 mb-8 text-center text-muted">{intro}</p>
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

      <aside className="hidden flex-col justify-between bg-navy p-12 text-white lg:flex xl:p-16">
        <div className="max-w-md">
          <p className="font-display text-3xl leading-tight font-bold tracking-tight xl:text-4xl">{panelTitle}</p>
          <p className="mt-3 text-lg text-white/80">{panelText}</p>
        </div>
        <BoardArt className="w-full max-w-lg self-center" />
      </aside>
    </div>
  );
}
