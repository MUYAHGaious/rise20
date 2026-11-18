import type { Metadata } from "next";
import Link from "next/link";
import { BoardArt } from "@/components/brand/BoardArt";
import { Emblem, type EmblemName } from "@/components/brand/Emblem";
import { Logo } from "@/components/brand/Logo";
import { PrototypeBanner } from "@/components/ui/PrototypeBanner";
import { BoardIcon, ChatIcon, ShieldIcon } from "@/components/ui/icons";

export const metadata: Metadata = { title: "Welcome" };

const POINTS = [
  { icon: BoardIcon, title: "See your board", text: "Your group of 15 and each member’s role, at a glance." },
  { icon: ChatIcon, title: "Talk in private", text: "A chat only the members of your board can read." },
  { icon: ShieldIcon, title: "Stay in control", text: "Your phone and WhatsApp stay hidden until you share them." },
];

const LEVELS: { name: string; emblem: EmblemName }[] = [
  { name: "GENESIS", emblem: "genesis" },
  { name: "IGNITE", emblem: "ignite" },
  { name: "ASCEND", emblem: "ascend" },
  { name: "SUMMIT", emblem: "summit" },
  { name: "APEX", emblem: "apex" },
];

const PANEL = "rounded-[1.5rem] bg-surface shadow-[0_10px_30px_-20px_rgb(16_27_48/0.35)] ring-1 ring-navy/5";

export default function WelcomePage() {
  return (
    <>
      <PrototypeBanner />
      <main className="mx-auto w-full max-w-6xl px-5 pt-5 pb-10 lg:px-8 lg:pt-8">
        <header className="flex items-center justify-between">
          <Logo size={40} />
          <Link href="/prototype/sign-in" className="inline-flex min-h-11 items-center rounded-full px-4 font-semibold text-navy hover:bg-ink">
            Sign in
          </Link>
        </header>

        {/* Hero: the board itself is the picture */}
        <section className="gold-card relative mt-5 overflow-hidden rounded-[2rem] px-6 pt-8 pb-7 sm:px-10 sm:pt-12 lg:grid lg:grid-cols-[1.05fr_1fr] lg:items-center lg:gap-10 lg:px-14 lg:py-16">
          <div>
            <h1 className="font-display text-[2.1rem] leading-[1.08] font-bold tracking-tight sm:text-5xl lg:text-[3.4rem]">
              Your community, organised around people.
            </h1>
            <p className="mt-4 max-w-md text-lg text-white/80">
              Join a board of fifteen, follow your journey through five levels, and stay close to the members around you.
            </p>
            <div className="mt-7 flex flex-col gap-3 sm:flex-row">
              <Link href="/prototype/register" className="inline-flex min-h-12 items-center justify-center rounded-full bg-gold px-7 py-3.5 font-semibold text-navy hover:bg-gold-soft">
                Create an account
              </Link>
              <Link href="/prototype/sign-in" className="inline-flex min-h-12 items-center justify-center rounded-full bg-white/10 px-7 py-3.5 font-semibold text-white ring-1 ring-white/25 hover:bg-white/15">
                I already have an account
              </Link>
            </div>
          </div>
          <BoardArt className="mx-auto mt-9 w-full max-w-md lg:mt-0 lg:max-w-none" />
        </section>

        <section aria-label="What you get" className="mt-5 grid gap-4 md:grid-cols-3">
          {POINTS.map((p) => (
            <div key={p.title} className={`flex gap-4 p-5 md:flex-col ${PANEL}`}>
              <span className="grid size-12 shrink-0 place-items-center rounded-full bg-navy text-gold">
                <p.icon size={24} />
              </span>
              <div>
                <h2 className="font-display text-lg font-semibold tracking-tight">{p.title}</h2>
                <p className="mt-0.5 text-muted">{p.text}</p>
              </div>
            </div>
          ))}
        </section>

        <section className={`mt-5 p-5 sm:p-7 ${PANEL}`}>
          <h2 className="font-display text-xl font-semibold tracking-tight">Five levels, one journey</h2>
          <p className="mt-1 text-muted">Every member starts at GENESIS. Your level is always visible on your dashboard.</p>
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
          <span>Terms</span>
          <span>Privacy</span>
          <span>Community rules</span>
          <Link href="/prototype/support" className="underline-offset-4 hover:text-fg hover:underline">
            Support
          </Link>
        </footer>
      </main>
    </>
  );
}
