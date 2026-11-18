"use client";

import { Moon, Sun } from "@phosphor-icons/react";
import { useSyncExternalStore } from "react";

import { THEME_KEY } from "./theme-script";

type Theme = "light" | "dark";

const listeners = new Set<() => void>();

function current(): Theme {
  return document.documentElement.dataset.theme === "dark" ? "dark" : "light";
}

function subscribe(onChange: () => void) {
  listeners.add(onChange);
  return () => {
    listeners.delete(onChange);
  };
}

function setTheme(theme: Theme) {
  document.documentElement.dataset.theme = theme;
  try {
    localStorage.setItem(THEME_KEY, theme);
  } catch {
    /* Storage unavailable: the choice still applies for this visit. */
  }
  for (const notify of listeners) notify();
}

export function ThemeToggle({ onDark = false, labels }: { onDark?: boolean; labels: { toDark: string; toLight: string } }) {
  const theme = useSyncExternalStore<Theme>(subscribe, current, () => "light");
  const dark = theme === "dark";
  return (
    <button
      type="button"
      onClick={() => setTheme(dark ? "light" : "dark")}
      aria-label={dark ? labels.toLight : labels.toDark}
      title={dark ? labels.toLight : labels.toDark}
      className={`grid size-11 shrink-0 place-items-center rounded-full ${
        onDark ? "bg-white/10 text-white ring-1 ring-white/20 hover:bg-white/15" : "bg-surface text-fg ring-1 ring-navy/10 hover:bg-ink"
      }`}
    >
      {dark ? <Sun size={20} weight="duotone" aria-hidden /> : <Moon size={20} weight="duotone" aria-hidden />}
    </button>
  );
}
