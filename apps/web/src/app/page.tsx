import type { Metadata } from "next";
import Link from "next/link";
import { BoardArt } from "@/components/brand/BoardArt";
import { Emblem, type EmblemName } from "@/components/brand/Emblem";
import { Logo } from "@/components/brand/Logo";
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

/** Welcome page: content laid directly on the page, sections divided by rules, no boxes. */
export default async function WelcomePage() {
  const t = await getTranslations("welcome");
  const tc = await getTranslations("common");
  return (
    <main className="mx-auto w-full max-w-6xl px-5 pt-5 pb-10 lg:px-8 lg:pt-8">
      <header className="flex items-center justify-between">
        <Logo size={40} />
        <div className="flex items-center gap-2">
          <LocaleSwitch />
          <ThemeToggle labels={{ toDark: tc("themeToDark"), toLight: tc("themeToLight") }} />
          <Link href="/support" className="hidden min-h-11 items-center rounded-full px-4 text-sm font-semibold text-muted hover:bg-ink hover:text-fg sm:inline-flex">
            {t("support")}
          </Link>
          <Link href="/sign-in" className="hidden min-h-11 items-center rounded-full px-4 font-semibold text-fg hover:bg-ink sm:inline-flex">
            {t("signIn")}
          </Link>
        </div>
      </header>

      <section className="py-12 lg:grid lg:grid-cols-[1.05fr_1fr] lg:items-center lg:gap-12 lg:py-20">
        <div>
          <h1 className="font-display text-[2.1rem] leading-[1.08] font-bold tracking-tight sm:text-5xl lg:text-[3.4rem]">{t("title")}</h1>
          <p className="mt-4 max-w-md text-lg text-muted">{t("lead")}</p>
          <div className="mt-8 flex flex-col gap-3 sm:flex-row">
            <Link href="/register" className="inline-flex min-h-12 items-center justify-center rounded-full bg-navy px-7 py-3.5 font-semibold text-white hover:bg-navy-2">
              {t("create")}
            </Link>
            <Link href="/sign-in" className="inline-flex min-h-12 items-center justify-center rounded-full border border-line-strong px-7 py-3.5 font-semibold text-fg hover:bg-ink">
              {t("haveAccount")}
            </Link>
          </div>
        </div>
        <div className="mt-12 rounded-sm bg-navy p-8 lg:mt-0 lg:p-12">
          <BoardArt className="mx-auto w-full max-w-md" />
        </div>
      </section>

      <section aria-label={t("whatYouGet")} className="grid gap-8 border-t border-line py-10 md:grid-cols-3">
        {POINTS.map((p) => (
          <div key={p.title}>
            <p.icon size={28} className="text-accent" />
            <h2 className="mt-3 font-display text-lg font-semibold tracking-tight">{t(p.title)}</h2>
            <p className="mt-1 text-muted">{t(p.text)}</p>
          </div>
        ))}
      </section>

      <section className="border-t border-line py-10">
        <h2 className="font-display text-xl font-semibold tracking-tight">{t("levelsTitle")}</h2>
        <p className="mt-1 text-muted">{t("levelsText")}</p>
        <ol className="mt-6 grid max-w-2xl grid-cols-5 gap-1 sm:gap-4">
          {LEVELS.map((l) => (
            <li key={l.name} className="flex flex-col items-center gap-2 text-center">
              <Emblem name={l.emblem} size={56} className="h-auto w-full max-w-14" />
              <span className="text-[10px] font-semibold tracking-wide sm:text-sm">{l.name}</span>
            </li>
          ))}
        </ol>
      </section>

      <footer className="flex flex-wrap gap-x-6 gap-y-2 border-t border-line pt-6 text-sm text-muted">
        <Link href="/legal/terms" className="underline-offset-4 hover:text-fg hover:underline">
          {t("terms")}
        </Link>
        <Link href="/legal/privacy" className="underline-offset-4 hover:text-fg hover:underline">
          {t("privacy")}
        </Link>
        <Link href="/legal/rules" className="underline-offset-4 hover:text-fg hover:underline">
          {t("rules")}
        </Link>
        <Link href="/support" className="underline-offset-4 hover:text-fg hover:underline">
          {t("support")}
        </Link>
      </footer>
    </main>
  );
}
