"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { AnimatePresence, MotionConfig, motion, useScroll, useTransform } from "motion/react";
import { useEffect, useRef, useState } from "react";
import { Logo } from "@/components/brand/Logo";
import { SignOutButton } from "@/components/nav/SignOutButton";
import { AvatarImage } from "@/components/ui/AvatarImage";
import { ChevronLeftIcon, ChevronRightIcon } from "@/components/ui/icons";
import { LocaleSwitch } from "@/components/ui/LocaleSwitch";
import { ThemeToggle } from "@/components/ui/ThemeToggle";
import { buttonPrimary, buttonSecondary } from "@/components/ui/layout";
import { vibrate } from "@/lib/haptics";

const HeroSculpture3D = dynamic(
  () => import("./HeroSculpture3D").then((m) => m.HeroSculpture3D),
  {
    ssr: false,
    loading: () => (
      <div aria-hidden="true" className="grid h-full w-full place-items-center">
        <div className="size-40 rounded-full border border-gold/30" />
      </div>
    ),
  },
);

const EASE = [0.22, 1, 0.36, 1] as const;

const STORY_SLIDES = [
  {
    step: "01",
    title: "Take your seat.",
    caption: "Join a 15-seat board through an invitation link and meet the Legend leading your circle.",
    image: "/images/slide-join.webp",
    alt: "Two friends smiling together in a sunlit cafe while checking a phone",
  },
  {
    step: "02",
    title: "Gift with clarity.",
    caption: "Send your entry gift directly, tap Gifted on your seat, and get confirmed in one tap.",
    image: "/images/slide-gift.webp",
    alt: "Community members warmly greeting each other in a bright modern space",
  },
  {
    step: "03",
    title: "Split and rise.",
    caption: "Every completed half splits forward on its own. Four confirmed gifts unlock the next level.",
    image: "/images/slide-rise.webp",
    alt: "Warm sunlit travertine architectural steps rising upward",
  },
] as const;

const LEVELS = [
  { num: "01", code: "GENESIS", gift: "$3", line: "Where every member starts their circle.", dot: "#3b6eb8" },
  { num: "02", code: "IGNITE", gift: "$12", line: "Separate boards with automatic inward progression.", dot: "#d46b2c" },
  { num: "03", code: "ASCEND", gift: "$48", line: "Gift one sustains the platform; seven go to the Legend.", dot: "#19806c" },
  { num: "04", code: "SUMMIT", gift: "$192", line: "High-trust leadership across active global circles.", dot: "#6f52bd" },
  { num: "05", code: "APEX", gift: "$768", line: "The final tier — completed circles, lasting legacy.", dot: "#b88924" },
] as const;

export type LandingCopy = {
  signIn: string;
  dashboard: string;
  myBoard: string;
  admin: string;
  create: string;
  support: string;
  terms: string;
  privacy: string;
  rules: string;
  themeToDark: string;
  themeToLight: string;
};

export type LandingMember = {
  name: string;
  initials: string;
  avatarUrl?: string | null;
  staff: boolean;
};

export function LandingExperience({
  copy,
  member = null,
}: {
  copy: LandingCopy;
  member?: LandingMember | null;
}) {
  const heroRef = useRef<HTMLElement>(null);
  const photoRef = useRef<HTMLElement>(null);
  const [slide, setSlide] = useState(0);
  const [paused, setPaused] = useState(false);

  const { scrollYProgress: heroScroll } = useScroll({
    target: heroRef,
    offset: ["start start", "end start"],
  });
  const sculptureY = useTransform(heroScroll, [0, 1], [0, -48]);
  const heroTextY = useTransform(heroScroll, [0, 1], [0, 24]);

  const { scrollYProgress: photoScroll } = useScroll({
    target: photoRef,
    offset: ["start end", "end start"],
  });
  const photoY = useTransform(photoScroll, [0, 1], ["-8%", "8%"]);

  useEffect(() => {
    if (paused) return;
    const id = setInterval(() => {
      setSlide((s) => (s + 1) % STORY_SLIDES.length);
    }, 5500);
    return () => clearInterval(id);
  }, [paused]);

  function stepSlide(delta: number) {
    vibrate("tap");
    setSlide((s) => (s + delta + STORY_SLIDES.length) % STORY_SLIDES.length);
  }

  const active = STORY_SLIDES[slide] ?? STORY_SLIDES[0];

  return (
    <MotionConfig reducedMotion="user">
      <div className="min-h-dvh overflow-x-clip bg-[var(--page)] text-fg">
        {/* Minimal frosted sticky navigation */}
        <header className="sticky top-0 z-40 border-b border-line/60 bg-[var(--page)]/85 backdrop-blur-md">
          <div className="mx-auto flex h-16 w-full max-w-6xl items-center justify-between gap-2 px-4 sm:h-[4.5rem] sm:gap-4 sm:px-5 lg:px-8">
            <Link href="/" className="shrink-0">
              <Logo size={32} />
            </Link>
            <nav aria-label="Landing" className="hidden items-center gap-7 text-sm font-medium text-muted md:flex">
              <a href="#how-it-works" className="transition-colors hover:text-fg">
                How it works
              </a>
              <a href="#levels" className="transition-colors hover:text-fg">
                Levels
              </a>
              <Link href="/support" className="transition-colors hover:text-fg">
                {copy.support}
              </Link>
            </nav>
            <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
              <LocaleSwitch />
              <ThemeToggle labels={{ toDark: copy.themeToDark, toLight: copy.themeToLight }} />
              {member ? (
                <>
                  {member.staff ? (
                    <Link
                      href="/admin"
                      data-haptic
                      className="hidden min-h-11 items-center whitespace-nowrap rounded-full px-3.5 text-sm font-semibold text-fg transition-colors hover:bg-ink sm:inline-flex"
                    >
                      {copy.admin}
                    </Link>
                  ) : null}
                  <Link
                    href="/home"
                    data-haptic
                    className="inline-flex min-h-10 items-center gap-1.5 whitespace-nowrap rounded-full bg-navy pr-3 pl-1 text-xs font-semibold text-white transition-colors hover:bg-navy-2 sm:min-h-11 sm:gap-2 sm:pr-4 sm:pl-1.5 sm:text-sm"
                  >
                    <span className="gold-card grid size-7 shrink-0 place-items-center overflow-hidden rounded-full text-[11px] font-bold shadow-none sm:size-8 sm:text-xs">
                      <AvatarImage src={member.avatarUrl} initials={member.initials} />
                    </span>
                    <span>{copy.dashboard}</span>
                  </Link>
                  <SignOutButton compact className="hidden sm:inline-flex" />
                </>
              ) : (
                <Link
                  href="/sign-in"
                  data-haptic
                  className="inline-flex min-h-11 items-center whitespace-nowrap rounded-full px-3 text-sm font-semibold text-fg transition-colors hover:bg-ink sm:px-4"
                >
                  {copy.signIn}
                </Link>
              )}
            </div>
          </div>
        </header>

        <main id="main">
          {/* 1. Minimalist 3D Hero */}
          <section
            ref={heroRef}
            className="mx-auto grid w-full max-w-6xl items-center gap-6 px-4 py-8 sm:px-5 sm:py-12 lg:min-h-[82svh] lg:grid-cols-[1.05fr_0.95fr] lg:gap-8 lg:px-8 lg:py-16"
          >
            <motion.div
              style={{ y: heroTextY }}
              initial={{ opacity: 0, y: 22 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.75, ease: EASE }}
              className="min-w-0 max-w-xl"
            >
              <p className="text-xs font-semibold tracking-[0.2em] text-accent uppercase">
                Five levels · Fifteen seats
              </p>
              <h1 className="mt-4 font-display text-[clamp(2.25rem,6vw,4.6rem)] leading-[1.04] font-bold tracking-[-0.03em] text-fg">
                People move forward together.
              </h1>
              <p className="mt-4 max-w-md text-base leading-relaxed text-muted sm:mt-5 sm:text-lg">
                A quiet, structured gifting circle designed for clarity, speed, and real human trust.
              </p>
              <div className="mt-7 grid grid-cols-1 gap-3 sm:mt-9 sm:flex sm:flex-wrap sm:items-center">
                {member ? (
                  <>
                    <Link href="/home" data-haptic className={`${buttonPrimary} w-full px-8 sm:w-auto`}>
                      {copy.dashboard}
                    </Link>
                    <Link href="/board" data-haptic className={`${buttonSecondary} w-full px-7 sm:w-auto`}>
                      {copy.myBoard}
                    </Link>
                  </>
                ) : (
                  <>
                    <Link href="/register" data-haptic className={`${buttonPrimary} w-full px-8 sm:w-auto`}>
                      {copy.create}
                    </Link>
                    <Link href="/sign-in" data-haptic className={`${buttonSecondary} w-full px-7 sm:w-auto`}>
                      {copy.signIn}
                    </Link>
                  </>
                )}
              </div>
            </motion.div>

            <motion.div
              style={{ y: sculptureY }}
              initial={{ opacity: 0, scale: 0.94 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ duration: 1, ease: EASE, delay: 0.1 }}
              className="relative mx-auto aspect-square w-full max-w-[17rem] min-w-0 overflow-hidden sm:max-w-[24rem] lg:max-w-[30rem]"
            >
              <HeroSculpture3D />
            </motion.div>
          </section>

          {/* 2. Full-bleed Parallax Editorial Band */}
          <section
            ref={photoRef}
            className="relative h-[60svh] min-h-[24rem] w-full overflow-hidden bg-navy"
          >
            <motion.img
              style={{ y: photoY }}
              src="/images/community-warmth.webp"
              alt="Smiling community members gathered warmly in natural golden sunlight"
              className="absolute inset-x-0 -top-[12%] h-[124%] w-full object-cover object-center"
            />
            <div className="absolute inset-0 bg-[#070c17]/48" />
            <div className="relative mx-auto flex h-full w-full max-w-6xl items-end px-5 pb-12 lg:px-8 lg:pb-16">
              <motion.div
                initial={{ opacity: 0, y: 24 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true, amount: "some" }}
                transition={{ duration: 0.75, ease: EASE }}
                className="max-w-xl text-white"
              >
                <p className="text-xs font-semibold tracking-[0.2em] text-gold-soft uppercase">
                  Built for real circles
                </p>
                <h2 className="mt-3 font-display text-[clamp(1.9rem,4vw,3.1rem)] leading-[1.08] font-bold tracking-[-0.025em]">
                  Transparent from the first seat to the final level.
                </h2>
              </motion.div>
            </div>
          </section>

          {/* 3. Interactive Editorial Slideshow (#how-it-works) */}
          <section
            id="how-it-works"
            className="mx-auto w-full max-w-6xl px-4 py-16 sm:px-5 sm:py-20 lg:px-8 lg:py-28"
            onMouseEnter={() => setPaused(true)}
            onMouseLeave={() => setPaused(false)}
          >
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: "some" }}
              transition={{ duration: 0.7, ease: EASE }}
              className="flex flex-wrap items-end justify-between gap-4 border-b border-line pb-6"
            >
              <div>
                <p className="text-xs font-semibold tracking-[0.2em] text-accent uppercase">
                  How it works
                </p>
                <h2 className="mt-2 font-display text-3xl font-bold tracking-tight sm:text-4xl">
                  Three simple steps.
                </h2>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => stepSlide(-1)}
                  aria-label="Previous slide"
                  className="grid size-11 cursor-pointer place-items-center rounded-full border border-line-strong text-fg transition-all duration-200 hover:bg-ink active:scale-95"
                >
                  <ChevronLeftIcon size={18} />
                </button>
                <button
                  type="button"
                  onClick={() => stepSlide(1)}
                  aria-label="Next slide"
                  className="grid size-11 cursor-pointer place-items-center rounded-full border border-line-strong text-fg transition-all duration-200 hover:bg-ink active:scale-95"
                >
                  <ChevronRightIcon size={18} />
                </button>
              </div>
            </motion.div>

            <div className="mt-10 grid items-center gap-8 lg:grid-cols-[1.2fr_0.8fr] lg:gap-14">
              <div className="relative aspect-[16/10] w-full overflow-hidden rounded-2xl bg-ink">
                <AnimatePresence mode="wait">
                  <motion.img
                    key={active.step}
                    src={active.image}
                    alt={active.alt}
                    initial={{ opacity: 0, scale: 1.03 }}
                    animate={{ opacity: 1, scale: 1 }}
                    exit={{ opacity: 0, scale: 0.99 }}
                    transition={{ duration: 0.55, ease: EASE }}
                    className="absolute inset-0 h-full w-full object-cover"
                  />
                </AnimatePresence>
              </div>

              <div>
                <AnimatePresence mode="wait">
                  <motion.div
                    key={active.step}
                    initial={{ opacity: 0, y: 16 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -12 }}
                    transition={{ duration: 0.45, ease: EASE }}
                  >
                    <p className="font-display text-sm font-semibold tracking-[0.2em] text-accent">
                      {active.step} / 03
                    </p>
                    <h3 className="mt-3 font-display text-3xl font-bold tracking-tight sm:text-4xl">
                      {active.title}
                    </h3>
                    <p className="mt-4 max-w-md text-lg leading-relaxed text-muted">
                      {active.caption}
                    </p>
                  </motion.div>
                </AnimatePresence>

                <div role="tablist" aria-label="Story slides" className="mt-6 flex items-center gap-1">
                  {STORY_SLIDES.map((s, idx) => (
                    <button
                      key={s.step}
                      type="button"
                      role="tab"
                      aria-selected={slide === idx}
                      aria-label={`Slide ${idx + 1}: ${s.title}`}
                      onClick={() => {
                        vibrate("tap");
                        setSlide(idx);
                      }}
                      className="flex min-h-11 cursor-pointer items-center px-1"
                    >
                      <span
                        className={`block h-1.5 rounded-full transition-all duration-300 ${
                          slide === idx ? "w-10 bg-gold" : "w-3 bg-line-strong/40 hover:bg-line-strong"
                        }`}
                      />
                    </button>
                  ))}
                </div>
              </div>
            </div>
          </section>

          {/* 4. Minimalist Five-Level Track (no cards, just clean typography & hairlines) */}
          <section id="levels" className="border-t border-line">
            <div className="mx-auto w-full max-w-6xl px-4 py-16 sm:px-5 sm:py-20 lg:px-8 lg:py-28">
              <motion.div
                initial={{ opacity: 0, y: 20 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true, amount: "some" }}
                transition={{ duration: 0.7, ease: EASE }}
                className="max-w-xl"
              >
                <p className="text-xs font-semibold tracking-[0.2em] text-accent uppercase">
                  The progression
                </p>
                <h2 className="mt-2 font-display text-3xl font-bold tracking-tight sm:text-4xl">
                  Five separate levels.
                </h2>
              </motion.div>

              <ol className="mt-10 divide-y divide-line border-y border-line sm:mt-12">
                {LEVELS.map((lv, i) => (
                  <motion.li
                    key={lv.code}
                    initial={{ opacity: 0, y: 18 }}
                    whileInView={{ opacity: 1, y: 0 }}
                    viewport={{ once: true, amount: "some" }}
                    transition={{ duration: 0.55, delay: i * 0.06, ease: EASE }}
                    className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1.5 py-5 sm:grid sm:grid-cols-[4rem_10rem_1fr_auto] sm:items-center sm:gap-3 sm:py-6"
                  >
                    <span className="hidden font-display text-sm font-semibold text-muted sm:inline">{lv.num}</span>
                    <span className="flex items-center gap-2.5 font-display text-xl font-bold tracking-tight">
                      <span className="font-display text-sm font-semibold text-muted sm:hidden">{lv.num}</span>
                      <span aria-hidden="true" className="size-2.5 shrink-0 rounded-full" style={{ background: lv.dot }} />
                      {lv.code}
                    </span>
                    <span className="order-last w-full text-sm text-muted sm:order-none sm:w-auto sm:text-base">{lv.line}</span>
                    <span className="font-display text-xl font-bold text-accent tabular-nums">{lv.gift}</span>
                  </motion.li>
                ))}
              </ol>
            </div>
          </section>

          {/* 5. Closing Band */}
          <section className="bg-navy text-white">
            <div className="mx-auto flex w-full max-w-6xl flex-col items-start justify-between gap-8 px-4 py-16 sm:px-5 sm:py-20 md:flex-row md:items-center lg:px-8 lg:py-24">
              <motion.div
                initial={{ opacity: 0, y: 20 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true, amount: "some" }}
                transition={{ duration: 0.7, ease: EASE }}
                className="max-w-lg"
              >
                <h2 className="font-display text-3xl font-bold tracking-tight sm:text-4xl">
                  Ready to join your circle?
                </h2>
                <p className="mt-3 text-white/75">
                  Open your invitation link, verify your email, and step into GENESIS.
                </p>
              </motion.div>
              <div className="flex w-full flex-col gap-3 sm:w-auto sm:flex-row sm:flex-wrap">
                <Link
                  href={member ? "/home" : "/register"}
                  data-haptic
                  className="inline-flex min-h-12 w-full cursor-pointer items-center justify-center rounded-full bg-gold px-8 font-semibold text-on-gold transition-all duration-200 ease-[cubic-bezier(0.22,1,0.36,1)] hover:-translate-y-px hover:bg-gold-soft active:scale-[0.97] sm:w-auto"
                >
                  {member ? copy.dashboard : copy.create}
                </Link>
                <Link
                  href="/support"
                  data-haptic
                  className="inline-flex min-h-12 w-full cursor-pointer items-center justify-center rounded-full border border-white/30 px-7 font-semibold text-white transition-all duration-200 hover:bg-white/10 active:scale-[0.97] sm:w-auto"
                >
                  {copy.support}
                </Link>
              </div>
            </div>
          </section>
        </main>

        <footer className="border-t border-line bg-[var(--page)]">
          <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center justify-between gap-4 px-4 py-6 text-sm text-muted sm:px-5 sm:py-8 lg:px-8">
            <Logo size={26} />
            <div className="flex flex-wrap gap-x-5 gap-y-1">
              <Link href="/legal/terms" className="inline-flex min-h-11 items-center underline-offset-4 hover:text-fg hover:underline">
                {copy.terms}
              </Link>
              <Link href="/legal/privacy" className="inline-flex min-h-11 items-center underline-offset-4 hover:text-fg hover:underline">
                {copy.privacy}
              </Link>
              <Link href="/legal/rules" className="inline-flex min-h-11 items-center underline-offset-4 hover:text-fg hover:underline">
                {copy.rules}
              </Link>
              <Link href="/support" className="inline-flex min-h-11 items-center underline-offset-4 hover:text-fg hover:underline">
                {copy.support}
              </Link>
            </div>
          </div>
        </footer>
      </div>
    </MotionConfig>
  );
}
