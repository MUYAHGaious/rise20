"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { Logo } from "@/components/brand/Logo";
import { SignOutButton } from "@/components/nav/SignOutButton";
import { ThemeToggle } from "@/components/ui/ThemeToggle";

const SECTIONS: { href: string; label: string; admin: boolean }[] = [
  { href: "/admin", label: "Overview", admin: false },
  { href: "/admin/members", label: "Members", admin: false },
  { href: "/admin/moderation", label: "Moderation", admin: false },
  { href: "/admin/support", label: "Support", admin: false },
  { href: "/admin/boards", label: "Boards", admin: true },
  { href: "/admin/proposals", label: "Seat proposals", admin: true },
  { href: "/admin/announcements", label: "Announcements", admin: true },
  { href: "/admin/invitations", label: "Invitations", admin: true },
  { href: "/admin/closures", label: "Account closures", admin: true },
  { href: "/admin/audit", label: "Audit log", admin: true },
  { href: "/admin/settings", label: "Settings", admin: true },
  { href: "/admin/demo", label: "Reorganisation demo", admin: true },
];

export function AdminShell({ admin, name, role, children }: { admin: boolean; name: string; role: string; children: ReactNode }) {
  const pathname = usePathname();
  const items = SECTIONS.filter((s) => admin || !s.admin);
  const active = (href: string) => (href === "/admin" ? pathname === "/admin" : pathname.startsWith(href));
  return (
    <div className="lg:flex">
      <nav aria-label="Administration" className="border-b border-line bg-surface lg:sticky lg:top-0 lg:flex lg:h-dvh lg:w-64 lg:shrink-0 lg:flex-col lg:border-r lg:border-b-0 lg:p-4">
        <div className="flex items-center justify-between gap-3 px-4 pt-4 lg:px-2 lg:pt-0 lg:pb-5">
          <div>
            <Link href="/home" className="inline-block">
              <Logo size={32} />
            </Link>
            <p className="mt-1 pl-0.5 text-sm text-muted">Administration</p>
          </div>
          <div className="flex items-center gap-1.5">
            <Link
              href="/home"
              className="inline-flex min-h-10 items-center rounded-full px-3 text-sm font-medium text-muted hover:bg-ink hover:text-fg lg:hidden"
            >
              Home
            </Link>
            <ThemeToggle labels={{ toDark: "Switch to dark theme", toLight: "Switch to light theme" }} />
            <SignOutButton compact className="lg:hidden" />
          </div>
        </div>
        <ul className="flex gap-1 overflow-x-auto px-3 py-2 lg:grid lg:overflow-visible lg:px-0 lg:py-0">
          {items.map((s) => (
            <li key={s.href} className="shrink-0">
              <Link
                href={s.href}
                aria-current={active(s.href) ? "page" : undefined}
                className={`flex min-h-11 items-center rounded-full px-4 text-sm font-medium ${active(s.href) ? "bg-navy text-white" : "text-muted hover:bg-ink hover:text-fg"}`}
              >
                {s.label}
              </Link>
            </li>
          ))}
        </ul>
        <div className="hidden lg:mt-auto lg:grid lg:gap-2 lg:pt-4">
          <Link href="/home" className="flex min-h-11 items-center rounded-full px-4 text-sm font-medium text-muted hover:bg-ink hover:text-fg">
            ← Back to member site
          </Link>
          <div className="flex items-center justify-between gap-2 border-t border-line pt-3">
            <span className="min-w-0 truncate text-sm">
              {name} <span className="text-muted">· {role.replace("_", " ")}</span>
            </span>
            <SignOutButton compact />
          </div>
        </div>
      </nav>
      <main id="main" className="mx-auto w-full max-w-6xl min-w-0 flex-1 px-4 py-6 sm:px-6 lg:px-10">
        {children}
      </main>
    </div>
  );
}
