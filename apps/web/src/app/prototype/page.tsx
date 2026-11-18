import type { Metadata } from "next";
import Link from "next/link";
import { PrototypeBanner } from "@/components/ui/PrototypeBanner";
import { buttonPrimary, buttonSecondary } from "@/components/ui/layout";
import { BoardIcon, ChatIcon, ShieldIcon } from "@/components/ui/icons";

export const metadata: Metadata = { title: "Welcome" };

const POINTS = [
  { icon: BoardIcon, title: "Your board", text: "See your group of 15 and each member’s role at a glance." },
  { icon: ChatIcon, title: "Private board chat", text: "Talk with your board in a space only its members can see." },
  { icon: ShieldIcon, title: "You control your details", text: "Your phone and WhatsApp stay hidden until you choose to share them." },
];

export default function WelcomePage() {
  return (
    <>
      <PrototypeBanner />
      <main className="mx-auto flex min-h-[calc(100dvh-2rem)] max-w-5xl flex-col px-4 py-10 sm:px-6">
        <p className="font-display text-2xl font-bold tracking-wide text-accent">RISE 20</p>
        <section className="mt-12 grid flex-1 content-center gap-10 lg:grid-cols-[1.2fr_1fr] lg:items-center">
          <div>
            <h1 className="font-display text-4xl leading-tight font-semibold sm:text-5xl">
              A structured community, <span className="text-accent">built around people.</span>
            </h1>
            <p className="mt-4 max-w-prose text-lg text-muted">
              Join a board, follow your journey through five levels, and stay connected with the members around you.
            </p>
            <div className="mt-8 flex flex-col gap-3 sm:flex-row">
              <Link href="/prototype/register" className={buttonPrimary}>Create an account</Link>
              <Link href="/prototype/sign-in" className={buttonSecondary}>Sign in</Link>
            </div>
          </div>
          <ul className="grid gap-3">
            {POINTS.map((p) => (
              <li key={p.title} className="flex gap-4 rounded-card border border-line bg-panel p-4">
                <span className="grid size-11 shrink-0 place-items-center rounded-full bg-ink text-accent">
                  <p.icon />
                </span>
                <div>
                  <h2 className="font-semibold">{p.title}</h2>
                  <p className="text-muted">{p.text}</p>
                </div>
              </li>
            ))}
          </ul>
        </section>
        <footer className="mt-12 flex flex-wrap gap-x-6 gap-y-2 text-sm text-muted">
          <span>Terms</span>
          <span>Privacy</span>
          <span>Community rules</span>
          <Link href="/prototype/support" className="underline-offset-4 hover:text-fg hover:underline">Support</Link>
        </footer>
      </main>
    </>
  );
}
