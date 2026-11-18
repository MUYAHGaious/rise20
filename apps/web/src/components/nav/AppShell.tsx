"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useSyncExternalStore, type ReactNode } from "react";
import { ChevronLeftIcon, ChevronRightIcon, CrossIcon, MoreIcon } from "@/components/ui/icons";
import { navItems, type NavItem } from "./nav-items";

type Badges = { chat: number; notifications: number };

const COLLAPSE_KEY = "rise20.sidebar.collapsed";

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

function badgeText(item: NavItem, badges: Badges): string {
  const n = item.badgeKey ? badges[item.badgeKey] : 0;
  return n > 0 ? `, ${n} unread` : "";
}

function Badge({ count }: { count: number }) {
  if (count <= 0) return null;
  return (
    <span aria-hidden="true" className="grid min-w-5 place-items-center rounded-full bg-gold px-1.5 text-[11px] font-bold leading-5 text-ink ring-2 ring-ink">
      {count > 99 ? "99+" : count}
    </span>
  );
}

export function AppShell({
  base,
  badges,
  member,
  children,
}: {
  base: string;
  badges: Badges;
  member: { name: string; initials: string };
  children: ReactNode;
}) {
  const pathname = usePathname();
  const items = navItems(base);
  const collapsed = useSyncExternalStore(subscribeCollapsed, readCollapsed, () => false);
  const more = useRef<HTMLDialogElement>(null);

  useEffect(() => more.current?.close(), [pathname]);

  const isActive = (href: string) => pathname === href || pathname.startsWith(`${href}/`);
  const secondary = items.filter((i) => !i.primary);
  const moreActive = secondary.some((i) => isActive(i.href));

  return (
    <div className="lg:flex">
      <a href="#main" className="sr-only z-50 rounded-full bg-gold px-4 py-2 text-ink focus:not-sr-only focus:fixed focus:top-2 focus:left-2">
        Skip to content
      </a>

      {/* Desktop: collapsible sidebar */}
      <nav
        aria-label="Main"
        className={`sticky top-0 hidden h-dvh shrink-0 flex-col bg-ink-deep/50 py-5 ring-1 ring-white/5 transition-[width] lg:flex ${
          collapsed ? "w-[76px] px-2.5" : "w-64 px-4"
        }`}
      >
        <div className={`mb-8 flex items-center ${collapsed ? "justify-center" : "justify-between pl-2"}`}>
          {collapsed ? null : <span className="font-display text-xl font-bold tracking-tight text-gold">RISE 20</span>}
          <button
            type="button"
            onClick={() => storeCollapsed(!collapsed)}
            aria-expanded={!collapsed}
            aria-label={collapsed ? "Expand menu" : "Collapse menu"}
            className="grid size-11 place-items-center rounded-full text-muted hover:bg-surface hover:text-white"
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
                  aria-label={collapsed ? `${item.label}${badgeText(item, badges)}` : undefined}
                  title={collapsed ? item.label : undefined}
                  className={`relative flex min-h-12 items-center gap-3 rounded-full px-4 text-[15px] font-medium ${
                    active ? "bg-gold text-ink" : "text-muted hover:bg-surface hover:text-white"
                  } ${collapsed ? "justify-center px-0" : ""}`}
                >
                  <item.icon />
                  {collapsed ? (
                    count > 0 ? <span aria-hidden="true" className="absolute top-2 right-3 size-2.5 rounded-full bg-gold ring-2 ring-ink" /> : null
                  ) : (
                    <>
                      <span className="flex-1">{item.label}</span>
                      {active ? null : <Badge count={count} />}
                      {count > 0 ? <span className="sr-only">{badgeText(item, badges)}</span> : null}
                    </>
                  )}
                </Link>
              </li>
            );
          })}
        </ul>
        <div className={`mt-auto flex items-center gap-3 rounded-full bg-surface/80 p-2 ${collapsed ? "justify-center" : ""}`}>
          <span className="gold-card grid size-10 shrink-0 place-items-center rounded-full text-sm font-bold shadow-none" aria-hidden="true">
            {member.initials}
          </span>
          {collapsed ? <span className="sr-only">{member.name}</span> : <span className="truncate pr-3 text-sm font-medium">{member.name}</span>}
        </div>
      </nav>

      <div className="min-w-0 flex-1">
        {/* Phone: slim top bar with the wordmark and the member's avatar */}
        <header className="flex items-center justify-between px-5 pt-4 lg:hidden">
          <span className="font-display text-lg font-bold tracking-tight text-gold">RISE 20</span>
          <Link href={`${base}/profile`} className="gold-card grid size-11 place-items-center rounded-full text-sm font-bold shadow-none">
            {member.initials}
            <span className="sr-only">, {member.name}, profile</span>
          </Link>
        </header>
        <main id="main" tabIndex={-1} className="mx-auto w-full max-w-xl px-5 pt-5 pb-32 lg:max-w-5xl lg:px-10 lg:pt-10 lg:pb-12">
          {children}
        </main>
      </div>

      {/* Phone and tablet: floating pill bar with four destinations plus More */}
      <nav
        aria-label="Main"
        className="fixed inset-x-3 bottom-[max(0.75rem,env(safe-area-inset-bottom))] z-40 mx-auto max-w-md rounded-[1.75rem] bg-[#16233b]/95 px-2 shadow-[0_18px_40px_-12px_rgb(0_0_0/0.7)] ring-1 ring-white/10 backdrop-blur lg:hidden"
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
                    className={`flex min-h-[4.25rem] flex-col items-center justify-center gap-1 text-[11px] font-medium ${active ? "text-white" : "text-muted"}`}
                  >
                    <span className={`relative grid h-8 w-14 place-items-center rounded-full ${active ? "bg-gold text-ink" : ""}`}>
                      <item.icon size={21} />
                      {count > 0 ? (
                        <span className="absolute -top-1.5 right-0.5">
                          <Badge count={count} />
                        </span>
                      ) : null}
                    </span>
                    <span>{item.label}</span>
                    {count > 0 ? <span className="sr-only">{badgeText(item, badges)}</span> : null}
                  </Link>
                </li>
              );
            })}
          <li>
            <button
              type="button"
              onClick={() => more.current?.showModal()}
              aria-haspopup="dialog"
              className={`flex min-h-[4.25rem] w-full flex-col items-center justify-center gap-1 text-[11px] font-medium ${moreActive ? "text-white" : "text-muted"}`}
            >
              <span className={`grid h-8 w-14 place-items-center rounded-full ${moreActive ? "bg-gold text-ink" : ""}`}>
                <MoreIcon size={21} />
              </span>
              <span>More</span>
            </button>
          </li>
        </ul>
      </nav>

      <dialog
        ref={more}
        aria-label="More destinations"
        onClick={(e) => {
          if (e.target === e.currentTarget) more.current?.close();
        }}
        className="mt-auto mb-0 w-full max-w-full rounded-t-[1.75rem] bg-surface p-0 text-white ring-1 ring-white/10 lg:hidden"
      >
        <div className="p-5 pb-[max(1.25rem,env(safe-area-inset-bottom))]">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="font-display text-lg font-semibold">More</h2>
            <button type="button" autoFocus onClick={() => more.current?.close()} aria-label="Close" className="grid size-11 place-items-center rounded-full bg-ink/60 text-muted hover:text-white">
              <CrossIcon size={18} />
            </button>
          </div>
          <ul className="grid gap-1.5">
            {secondary.map((item) => (
              <li key={item.href}>
                <Link
                  href={item.href}
                  aria-current={isActive(item.href) ? "page" : undefined}
                  className={`flex min-h-14 items-center gap-4 rounded-2xl px-3 font-medium ${isActive(item.href) ? "bg-gold text-ink" : "hover:bg-ink/50"}`}
                >
                  <span className={`grid size-10 place-items-center rounded-full ${isActive(item.href) ? "bg-ink/15" : "bg-ink/60 text-gold"}`}>
                    <item.icon />
                  </span>
                  {item.label}
                </Link>
              </li>
            ))}
          </ul>
        </div>
      </dialog>
    </div>
  );
}
