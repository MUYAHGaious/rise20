"use client";

import Link from "next/link";
import { MotionConfig, motion } from "motion/react";
import { useTranslations } from "next-intl";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useSyncExternalStore, type ReactNode } from "react";
import { ChevronLeftIcon, ChevronRightIcon, CrossIcon, MoreIcon, ShieldIcon } from "@/components/ui/icons";
import { SignOutButton } from "./SignOutButton";
import { navItems, type NavItem } from "./nav-items";
import { Logo } from "@/components/brand/Logo";
import { AvatarImage } from "@/components/ui/AvatarImage";
import { LocaleSwitch } from "@/components/ui/LocaleSwitch";
import { ThemeToggle } from "@/components/ui/ThemeToggle";

type Badges = { chat: number; notifications: number };

const COLLAPSE_KEY = "rise20.sidebar.collapsed";
const PILL = { type: "spring", stiffness: 520, damping: 40 } as const;

/* The sidebar's collapsed state is remembered in localStorage when available,
   and in memory otherwise (private browsing can block storage). */
let collapsedInMemory = false;
const listeners = new Set<() => void>();

function readCollapsed(): boolean {
  try {
    const stored = window.localStorage.getItem(COLLAPSE_KEY);
    return stored === null ? collapsedInMemory : stored === "1";
  } catch {
    return collapsedInMemory;
  }
}

function storeCollapsed(value: boolean) {
  collapsedInMemory = value;
  try {
    window.localStorage.setItem(COLLAPSE_KEY, value ? "1" : "0");
  } catch {
    /* Storage unavailable: the in-memory value still applies for this visit. */
  }
  for (const notify of listeners) notify();
}

function subscribeCollapsed(onChange: () => void) {
  listeners.add(onChange);
  window.addEventListener("storage", onChange);
  return () => {
    listeners.delete(onChange);
    window.removeEventListener("storage", onChange);
  };
}

function Badge({ count }: { count: number }) {
  if (count <= 0) return null;
  return (
    <span aria-hidden="true" className="grid min-w-5 place-items-center rounded-full bg-gold px-1.5 text-[11px] font-bold leading-5 text-on-gold ring-2 ring-surface">
      {count > 99 ? "99+" : count}
    </span>
  );
}

export function AppShell({
  base,
  badges,
  member,
  staff = false,
  children,
}: {
  base: string;
  badges: Badges;
  member: { name: string; initials: string; avatarUrl?: string | null };
  /** Moderators and administrators also see a link to the admin console. */
  staff?: boolean;
  children: ReactNode;
}) {
  const pathname = usePathname();
  const t = useTranslations("common");
  const tn = useTranslations("nav");
  const badgeText = (item: NavItem) => {
    const n = item.badgeKey ? badges[item.badgeKey] : 0;
    return n > 0 ? `, ${t("unread", { count: n })}` : "";
  };
  const themeLabels = { toDark: t("themeToDark"), toLight: t("themeToLight") };
  const items = navItems(base);
  const collapsed = useSyncExternalStore(subscribeCollapsed, readCollapsed, () => false);
  const more = useRef<HTMLDialogElement>(null);

  useEffect(() => more.current?.close(), [pathname]);

  const isActive = (href: string) => pathname === href || pathname.startsWith(`${href}/`);
  const secondary = items.filter((i) => !i.primary);
  const moreActive = secondary.some((i) => isActive(i.href));

  return (
    <MotionConfig reducedMotion="user">
    <div className="lg:flex">
      <a href="#main" className="sr-only z-50 rounded-full bg-gold px-4 py-2 text-on-gold focus:not-sr-only focus:fixed focus:top-2 focus:left-2">
        {t("skip")}
      </a>

      {/* Desktop: collapsible sidebar */}
      <nav
        aria-label="Main"
        className={`sticky top-0 hidden h-dvh shrink-0 flex-col bg-surface py-5 ring-1 ring-navy/10 transition-[width] lg:flex ${
          collapsed ? "w-[76px] px-2.5" : "w-64 px-4"
        }`}
      >
        <div className={`mb-8 flex items-center ${collapsed ? "justify-center" : "justify-between pl-2"}`}>
          {collapsed ? null : (
            <Link href={`${base}/home`} className="shrink-0">
              <Logo size={34} />
            </Link>
          )}
          <button
            type="button"
            onClick={() => storeCollapsed(!collapsed)}
            aria-expanded={!collapsed}
            aria-label={collapsed ? t("expandMenu") : t("collapseMenu")}
            className="grid size-11 place-items-center rounded-full text-muted hover:bg-surface hover:text-fg"
          >
            {collapsed ? <ChevronRightIcon /> : <ChevronLeftIcon />}
          </button>
        </div>
        <ul className="grid gap-1.5">
          {items.map((item) => {
            const active = isActive(item.href);
            const count = item.badgeKey ? badges[item.badgeKey] : 0;
            return (
              <li key={item.href}>
                <Link
                  href={item.href}
                  aria-current={active ? "page" : undefined}
                  aria-label={collapsed ? `${tn(item.key)}${badgeText(item)}` : undefined}
                  title={collapsed ? tn(item.key) : undefined}
                  className={`relative flex min-h-12 items-center gap-3 rounded-full px-4 text-[15px] font-medium ${
                    active ? "text-white" : "text-muted hover:bg-ink hover:text-fg"
                  } ${collapsed ? "justify-center px-0" : ""}`}
                >
                  {active ? <motion.span layoutId="side-pill" className="absolute inset-0 rounded-full bg-navy" transition={PILL} /> : null}
                  <span className="relative grid">
                    <item.icon />
                  </span>
                  {collapsed ? (
                    count > 0 ? <span aria-hidden="true" className="absolute top-2 right-3 size-2.5 rounded-full bg-gold ring-2 ring-surface" /> : null
                  ) : (
                    <>
                      <span className="relative flex-1">{tn(item.key)}</span>
                      {active ? null : <Badge count={count} />}
                      {count > 0 ? <span className="sr-only">{badgeText(item)}</span> : null}
                    </>
                  )}
                </Link>
              </li>
            );
          })}
        </ul>
        {staff ? (
          <Link
            href="/admin"
            title={collapsed ? "Admin console" : undefined}
            aria-label={collapsed ? "Admin console" : undefined}
            className={`mt-4 flex min-h-12 items-center gap-3 rounded-full border border-dashed border-line-strong px-4 text-[15px] font-medium text-fg hover:bg-ink ${collapsed ? "justify-center px-0" : ""}`}
          >
            <ShieldIcon />
            {collapsed ? null : "Admin console"}
          </Link>
        ) : null}
        <div className={`mt-auto mb-3 flex items-center gap-2 ${collapsed ? "flex-col" : "px-1"}`}>
          {collapsed ? null : <LocaleSwitch />}
          <ThemeToggle labels={themeLabels} />
        </div>
        <div className={`flex items-center gap-3 border-t border-line pt-4 ${collapsed ? "justify-center" : ""}`}>
          <span className="gold-card grid size-10 shrink-0 place-items-center overflow-hidden rounded-full text-sm font-bold shadow-none" aria-hidden="true">
            <AvatarImage src={member.avatarUrl} initials={member.initials} />
          </span>
          {collapsed ? <span className="sr-only">{member.name}</span> : <span className="min-w-0 flex-1 truncate text-sm font-medium">{member.name}</span>}
          <SignOutButton compact />
        </div>
      </nav>

      <div className="min-w-0 flex-1">
        {/* Phone: slim top bar with the wordmark and the member's avatar */}
        <header className="flex items-center justify-between gap-2 px-4 pt-3.5 lg:hidden">
          <Link href={`${base}/home`} className="shrink-0">
            <Logo size={30} />
          </Link>
          <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
            <LocaleSwitch />
            <ThemeToggle labels={themeLabels} />
            <SignOutButton compact className="hidden sm:inline-flex" />
            <Link href={`${base}/profile`} className="gold-card grid size-10 shrink-0 place-items-center overflow-hidden rounded-full text-sm font-bold shadow-none sm:size-11">
              <AvatarImage src={member.avatarUrl} initials={member.initials} />
              <span className="sr-only">, {t("profileOf", { name: member.name })}</span>
            </Link>
          </div>
        </header>
        <main id="main" tabIndex={-1} className="mx-auto w-full max-w-xl px-5 pt-5 pb-32 md:max-w-3xl lg:max-w-5xl lg:px-10 lg:pt-10 lg:pb-12">
          {children}
        </main>
      </div>

      {/* Phone and tablet: a frosted bottom bar with four destinations plus More */}
      <nav
        aria-label="Main"
        className="fixed inset-x-0 bottom-0 z-40 border-t border-line/80 bg-surface/90 px-2 pb-[env(safe-area-inset-bottom)] backdrop-blur-md lg:hidden"
      >
        <ul className="grid grid-cols-5">
          {items
            .filter((i) => i.primary)
            .map((item) => {
              const active = isActive(item.href);
              const count = item.badgeKey ? badges[item.badgeKey] : 0;
              return (
                <li key={item.href}>
                  <Link
                    href={item.href}
                    aria-current={active ? "page" : undefined}
                    className={`flex min-h-[4.25rem] flex-col items-center justify-center gap-1 text-[11px] font-medium ${active ? "text-fg" : "text-muted"}`}
                  >
                    <span className={`relative grid h-8 w-14 place-items-center rounded-full ${active ? "text-white" : ""}`}>
                      {active ? <motion.span layoutId="nav-pill" className="absolute inset-0 rounded-full bg-navy" transition={PILL} /> : null}
                      <span className="relative grid">
                        <item.icon size={22} />
                      </span>
                      {count > 0 ? (
                        <span className="absolute -top-1.5 right-0.5">
                          <Badge count={count} />
                        </span>
                      ) : null}
                    </span>
                    <span>{tn(item.key)}</span>
                    {count > 0 ? <span className="sr-only">{badgeText(item)}</span> : null}
                  </Link>
                </li>
              );
            })}
          <li>
            <button
              type="button"
              onClick={() => more.current?.showModal()}
              aria-haspopup="dialog"
              className={`flex min-h-[4.25rem] w-full flex-col items-center justify-center gap-1 text-[11px] font-medium ${moreActive ? "text-fg" : "text-muted"}`}
            >
              <span className={`relative grid h-8 w-14 place-items-center rounded-full ${moreActive ? "text-white" : ""}`}>
                {moreActive ? <motion.span layoutId="nav-pill" className="absolute inset-0 rounded-full bg-navy" transition={PILL} /> : null}
                <span className="relative grid">
                  <MoreIcon size={22} />
                </span>
              </span>
              <span>{t("more")}</span>
            </button>
          </li>
        </ul>
      </nav>

      <dialog
        ref={more}
        aria-label={t("moreDestinations")}
        onClick={(e) => {
          if (e.target === e.currentTarget) more.current?.close();
        }}
        className="mt-auto mb-0 w-full max-w-full rounded-t-[1.75rem] bg-surface p-0 text-fg ring-1 ring-navy/10 lg:hidden"
      >
        <div className="p-5 pb-[max(1.25rem,env(safe-area-inset-bottom))]">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="font-display text-lg font-semibold">{t("more")}</h2>
            <button type="button" autoFocus onClick={() => more.current?.close()} aria-label={t("close")} className="grid size-11 place-items-center rounded-full bg-ink/60 text-muted hover:text-fg">
              <CrossIcon size={18} />
            </button>
          </div>
          <ul className="grid gap-1.5">
            {staff ? (
              <li>
                <Link href="/admin" className="flex min-h-14 items-center gap-4 rounded-2xl px-3 font-medium hover:bg-ink/50">
                  <span className="grid size-10 place-items-center rounded-full bg-ink/60 text-accent">
                    <ShieldIcon />
                  </span>
                  Admin console
                </Link>
              </li>
            ) : null}
            {secondary.map((item) => (
              <li key={item.href}>
                <Link
                  href={item.href}
                  aria-current={isActive(item.href) ? "page" : undefined}
                  className={`flex min-h-14 items-center gap-4 rounded-2xl px-3 font-medium ${isActive(item.href) ? "bg-navy text-white" : "hover:bg-ink/50"}`}
                >
                  <span className={`grid size-10 place-items-center rounded-full ${isActive(item.href) ? "bg-ink/15" : "bg-ink/60 text-accent"}`}>
                    <item.icon />
                  </span>
                  {tn(item.key)}
                </Link>
              </li>
            ))}
          </ul>
          <SignOutButton className="mt-3 w-full justify-center border border-line" />
        </div>
      </dialog>
    </div>
    </MotionConfig>
  );
}
