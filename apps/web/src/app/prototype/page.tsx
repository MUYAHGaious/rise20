import type { Metadata } from "next";
import Link from "next/link";
import { BoardArt } from "@/components/brand/BoardArt";
import { Emblem, type EmblemName } from "@/components/brand/Emblem";
import { Logo } from "@/components/brand/Logo";
import { PrototypeBanner } from "@/components/ui/PrototypeBanner";
import { LocaleSwitch } from "@/components/ui/LocaleSwitch";
import { ThemeToggle } from "@/components/ui/ThemeToggle";
import { BoardIcon, ChatIcon, ShieldIcon } from "@/components/ui/icons";
import { getTranslations } from "next-intl/server";

export const metadata: Metadata = { title: "Welcome" };

const POINTS = [
  { icon: BoardIcon, title: "p1Title", text: "p1Text" },
  { icon: ChatIcon, title: "p2Title", text: "p2Text" },
  { icon: ShieldIcon, title: "p3Title", text: "p3Text" },
] as const;

const LEVELS: { name: string; emblem: EmblemName }[] = [
  { name: "GENESIS", emblem: "genesis" },
  { name: "IGNITE", emblem: "ignite" },
  { name: "ASCEND", emblem: "ascend" },
  { name: "SUMMIT", emblem: "summit" },
  { name: "APEX", emblem: "apex" },
];

const PANEL = "rounded-[1.5rem] bg-surface shadow-[0_10px_30px_-20px_rgb(16_27_48/0.35)] ring-1 ring-navy/5";

export default async function WelcomePage() {
  const t = await getTranslations("welcome");
  const tc = await getTranslations("common");
  return (
    <>
      <PrototypeBanner />
      <main className="mx-auto w-full max-w-6xl px-5 pt-5 pb-10 lg:px-8 lg:pt-8">
        <header className="flex items-center justify-between">
          <Logo size={40} />
          <div className="flex items-center gap-2">
            <LocaleSwitch />
            <ThemeToggle labels={{ toDark: tc("themeToDark"), toLight: tc("themeToLight") }} />
            <Link href="/prototype/sign-in" className="hidden min-h-11 items-center rounded-full px-4 font-semibold text-fg hover:bg-ink sm:inline-flex">
              {t("signIn")}
            </Link>
          </div>
        </header>

        {/* Hero: the board itself is the picture */}
        <section className="gold-card relative mt-5 overflow-hidden rounded-[2rem] px-6 pt-8 pb-7 sm:px-10 sm:pt-12 lg:grid lg:grid-cols-[1.05fr_1fr] lg:items-center lg:gap-10 lg:px-14 lg:py-16">
          <div>
            <h1 className="font-display text-[2.1rem] leading-[1.08] font-bold tracking-tight sm:text-5xl lg:text-[3.4rem]">
              {t("title")}
            </h1>
            <p className="mt-4 max-w-md text-lg text-white/80">
              {t("lead")}
            </p>
            <div className="mt-7 flex flex-col gap-3 sm:flex-row">
              <Link href="/prototype/register" className="inline-flex min-h-12 items-center justify-center rounded-full bg-gold px-7 py-3.5 font-semibold text-on-gold hover:bg-gold-soft">
                {t("create")}
              </Link>
              <Link href="/prototype/sign-in" className="inline-flex min-h-12 items-center justify-center rounded-full bg-white/10 px-7 py-3.5 font-semibold text-white ring-1 ring-white/25 hover:bg-white/15">
                {t("haveAccount")}
              </Link>
            </div>
          </div>
          <BoardArt className="mx-auto mt-9 w-full max-w-md lg:mt-0 lg:max-w-none" />
        </section>

        <section aria-label={t("whatYouGet")} className="mt-5 grid gap-4 md:grid-cols-3">
          {POINTS.map((p) => (
            <div key={p.title} className={`flex gap-4 p-5 md:flex-col ${PANEL}`}>
              <span className="grid size-12 shrink-0 place-items-center rounded-full bg-navy text-gold">
                <p.icon size={24} />
              </span>
              <div>
                <h2 className="font-display text-lg font-semibold tracking-tight">{t(p.title)}</h2>
                <p className="mt-0.5 text-muted">{t(p.text)}</p>
              </div>
            </div>
          ))}
        </section>

        <section className={`mt-5 p-5 sm:p-7 ${PANEL}`}>
          <h2 className="font-display text-xl font-semibold tracking-tight">{t("levelsTitle")}</h2>
          <p className="mt-1 text-muted">{t("levelsText")}</p>
          <ol className="mt-5 grid grid-cols-5 gap-1 sm:gap-4">
            {LEVELS.map((l) => (
              <li key={l.name} className="flex flex-col items-center gap-2 text-center">
                <Emblem name={l.emblem} size={56} className="h-auto w-full max-w-14" />
                <span className="text-[10px] font-semibold tracking-wide sm:text-sm">{l.name}</span>
              </li>
            ))}
          </ol>
        </section>

        <footer className="mt-8 flex flex-wrap gap-x-6 gap-y-2 text-sm text-muted">
          <Link href="/prototype/legal/terms" className="underline-offset-4 hover:text-fg hover:underline">
            {t("terms")}
          </Link>
          <Link href="/prototype/legal/privacy" className="underline-offset-4 hover:text-fg hover:underline">
            {t("privacy")}
          </Link>
          <Link href="/prototype/legal/rules" className="underline-offset-4 hover:text-fg hover:underline">
            {t("rules")}
          </Link>
          <Link href="/prototype/support" className="underline-offset-4 hover:text-fg hover:underline">
            {t("support")}
          </Link>
        </footer>
      </main>
    </>
  );
}
