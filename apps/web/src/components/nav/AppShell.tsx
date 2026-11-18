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
    <span aria-hidden="true" className="grid min-w-5 place-items-center rounded-full bg-gold px-1.5 text-[11px] font-bold leading-5 text-ink">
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
      <a href="#main" className="sr-only z-50 rounded-lg bg-gold px-4 py-2 text-ink focus:not-sr-only focus:fixed focus:top-2 focus:left-2">
        Skip to content
      </a>

      {/* Desktop: collapsible sidebar */}
      <nav
        aria-label="Main"
        className={`sticky top-0 hidden h-dvh shrink-0 flex-col border-r border-line bg-ink-deep/60 py-4 transition-[width] lg:flex ${
          collapsed ? "w-[72px] px-2" : "w-60 px-3"
        }`}
      >
        <div className={`mb-6 flex items-center ${collapsed ? "justify-center" : "justify-between px-2"}`}>
          {collapsed ? null : <span className="font-display text-xl font-bold tracking-wide text-gold">RISE 20</span>}
          <button
            type="button"
            onClick={() => storeCollapsed(!collapsed)}
            aria-expanded={!collapsed}
            aria-label={collapsed ? "Expand menu" : "Collapse menu"}
            className="grid size-11 place-items-center rounded-lg text-muted hover:bg-panel hover:text-white"
          >
            {collapsed ? <ChevronRightIcon /> : <ChevronLeftIcon />}
          </button>
        </div>
        <ul className="grid gap-1">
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
                  className={`relative flex min-h-11 items-center gap-3 rounded-xl px-3 text-sm font-medium ${
                    active ? "bg-panel text-gold" : "text-muted hover:bg-panel/60 hover:text-white"
                  } ${collapsed ? "justify-center" : ""}`}
                >
                  <item.icon />
                  {collapsed ? (
                    count > 0 ? <span aria-hidden="true" className="absolute top-2 right-3 size-2 rounded-full bg-gold" /> : null
                  ) : (
                    <>
                      <span className="flex-1">{item.label}</span>
                      <Badge count={count} />
                      {count > 0 ? <span className="sr-only">{badgeText(item, badges)}</span> : null}
                    </>
                  )}
                </Link>
              </li>
            );
          })}
        </ul>
        <div className={`mt-auto flex items-center gap-3 rounded-xl p-2 ${collapsed ? "justify-center" : ""}`}>
          <span className="grid size-9 place-items-center rounded-full border-2 border-gold bg-ink text-xs font-bold text-gold-soft" aria-hidden="true">
            {member.initials}
          </span>
          {collapsed ? <span className="sr-only">{member.name}</span> : <span className="truncate text-sm">{member.name}</span>}
        </div>
      </nav>

      <div className="min-w-0 flex-1">
        <main id="main" tabIndex={-1} className="mx-auto w-full max-w-5xl px-4 pt-5 pb-28 sm:px-6 lg:px-10 lg:pt-8 lg:pb-12">
          {children}
        </main>
      </div>

      {/* Phone and tablet: bottom bar with four destinations plus More */}
      <nav aria-label="Main" className="fixed inset-x-0 bottom-0 z-40 border-t border-line bg-ink-deep/95 pb-[env(safe-area-inset-bottom)] backdrop-blur lg:hidden">
        <ul className="mx-auto grid max-w-lg grid-cols-5">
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
                    className={`relative flex min-h-16 flex-col items-center justify-center gap-1 text-[11px] font-medium ${active ? "text-gold" : "text-muted"}`}
                  >
                    <span className="relative">
                      <item.icon size={22} />
                      {count > 0 ? (
                        <span className="absolute -top-1.5 -right-3">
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
              className={`flex min-h-16 w-full flex-col items-center justify-center gap-1 text-[11px] font-medium ${moreActive ? "text-gold" : "text-muted"}`}
            >
              <MoreIcon size={22} />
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
        className="mt-auto mb-0 w-full max-w-full rounded-t-2xl border border-line bg-panel p-0 text-white lg:hidden"
      >
        <div className="p-4 pb-[max(1rem,env(safe-area-inset-bottom))]">
          <div className="mb-2 flex items-center justify-between">
            <h2 className="text-sm font-semibold uppercase tracking-widest text-muted">More</h2>
            <button type="button" autoFocus onClick={() => more.current?.close()} aria-label="Close" className="grid size-11 place-items-center rounded-full text-muted hover:text-white">
              <CrossIcon size={18} />
            </button>
          </div>
          <ul className="grid gap-1">
            {secondary.map((item) => (
              <li key={item.href}>
                <Link
                  href={item.href}
                  aria-current={isActive(item.href) ? "page" : undefined}
                  className={`flex min-h-12 items-center gap-3 rounded-xl px-3 ${isActive(item.href) ? "bg-ink text-gold" : "hover:bg-ink/60"}`}
                >
                  <item.icon /> {item.label}
                </Link>
              </li>
            ))}
          </ul>
        </div>
      </dialog>
    </div>
  );
}
