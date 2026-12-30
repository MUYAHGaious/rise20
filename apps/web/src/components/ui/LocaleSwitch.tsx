"use client";

import { useLocale, useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { LOCALES, LOCALE_NAME, saveLocale, type Locale } from "@/i18n/locales";

/** Switches the interface language. The choice is kept in a cookie for a year. */
export function LocaleSwitch({ onDark = false }: { onDark?: boolean }) {
  const active = useLocale();
  const t = useTranslations("common");
  const router = useRouter();

  function choose(locale: Locale) {
    saveLocale(locale);
    router.refresh();
  }

  return (
    <div role="group" aria-label={t("language")} className={`inline-flex h-10 shrink-0 items-center rounded-full p-0.5 ring-1 sm:h-11 sm:p-1 ${onDark ? "bg-white/10 ring-white/20" : "bg-surface ring-navy/10"}`}>
      {LOCALES.map((locale) => {
        const on = locale === active;
        return (
          <button
            key={locale}
            type="button"
            lang={locale}
            aria-pressed={on}
            onClick={() => choose(locale)}
            className={`grid h-9 min-w-9 place-items-center rounded-full px-2 text-xs font-semibold uppercase sm:min-w-11 sm:text-sm ${
              on ? (onDark ? "bg-white text-on-gold" : "bg-navy text-white") : onDark ? "text-white" : "text-muted hover:text-fg"
            }`}
          >
            <span aria-hidden="true">{locale}</span>
            <span className="sr-only normal-case">{LOCALE_NAME[locale]}</span>
          </button>
        );
      })}
    </div>
  );
}
