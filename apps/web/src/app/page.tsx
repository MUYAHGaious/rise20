import Link from "next/link";
import { PrototypeBanner } from "@/components/ui/PrototypeBanner";

const SCREENS = [
  { href: "/prototype", label: "Welcome", note: "Public landing page" },
  { href: "/prototype/register", label: "Create an account", note: "Registration form" },
  { href: "/prototype/sign-in", label: "Sign in", note: "Email or username" },
  { href: "/prototype/home", label: "Home", note: "Member dashboard" },
  { href: "/prototype/board", label: "My Board", note: "15-position board and member cards" },
  { href: "/prototype/journey", label: "My Journey", note: "Five levels" },
  { href: "/prototype/invitations", label: "Invitations", note: "Expiring links" },
  { href: "/prototype/community", label: "Community", note: "Announcements and directory" },
  { href: "/prototype/chat", label: "Board Chat", note: "Private board chat" },
  { href: "/prototype/notifications", label: "Notifications", note: "Account, chat and review updates" },
  { href: "/prototype/profile", label: "Profile", note: "Details, privacy, devices" },
  { href: "/prototype/support", label: "Support", note: "Help centre and contact form" },
  { href: "/prototype/admin", label: "Admin overview", note: "Administration console" },
];

export default function Index() {
  return (
    <>
      <PrototypeBanner />
      <main className="mx-auto max-w-3xl px-4 py-10">
        <p className="font-display text-2xl font-bold text-accent">RISE 20</p>
        <h1 className="mt-6 font-display text-4xl font-semibold">Screen prototypes</h1>
        <p className="mt-2 text-muted">Clickable screens on fictional data, for design review. Resize the window to see the phone and desktop layouts.</p>
        <ul className="mt-8 grid gap-2 sm:grid-cols-2">
          {SCREENS.map((s) => (
            <li key={s.href}>
              <Link href={s.href} className="flex min-h-16 flex-col justify-center rounded-card border border-line bg-panel px-4 py-3 hover:border-gold/60">
                <span className="font-semibold">{s.label}</span>
                <span className="text-sm text-muted">{s.note}</span>
              </Link>
            </li>
          ))}
        </ul>
      </main>
    </>
  );
}
