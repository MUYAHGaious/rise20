"use client";

import Link from "next/link";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useState } from "react";
import { ChevronRightIcon } from "@/components/ui/icons";
import { LottiePlayer } from "@/components/ui/LottiePlayer";
import { vibrate } from "@/lib/haptics";

const SLIDES = [
  {
    eyebrow: "Quick tip · 01",
    title: "Tap your seat, hit Gifted",
    text: "Once you send your gift, alert the Legend right from your own seat on the board.",
    href: "/board",
    cta: "Open board",
    lottie: "dollar-chest",
  },
  {
    eyebrow: "Quick tip · 02",
    title: "One side splits at a time",
    text: "Your side moves forward the moment all 4 Sparks are confirmed — no waiting on the other side.",
    href: "/journey",
    cta: "View journey",
    lottie: "isometric-blocks",
  },
  {
    eyebrow: "Quick tip · 03",
    title: "Stay protected with Auto-Join",
    text: "Turn on Auto-Join in Profile so you never miss the 24-hour window after 4 gifts.",
    href: "/profile",
    cta: "Open profile",
    lottie: "constellation",
  },
] as const;

export function HomeHighlightsSlideshow() {
  const [index, setIndex] = useState(0);
  const [paused, setPaused] = useState(false);

  useEffect(() => {
    if (paused) return;
    const id = setInterval(() => setIndex((i) => (i + 1) % SLIDES.length), 6000);
    return () => clearInterval(id);
  }, [paused]);

  const current = SLIDES[index] ?? SLIDES[0];

  return (
    <section
      aria-label="Highlights"
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
      className="relative overflow-hidden rounded-2xl bg-navy px-5 py-5 text-white"
    >
      <AnimatePresence mode="wait">
        <motion.div
          key={current.eyebrow}
          initial={{ opacity: 0, x: 14 }}
          animate={{ opacity: 1, x: 0 }}
          exit={{ opacity: 0, x: -14 }}
          transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }}
          className="flex items-center justify-between gap-5"
        >
          <div className="min-w-0">
            <p className="text-[11px] font-semibold tracking-[0.18em] text-gold-soft uppercase">
              {current.eyebrow}
            </p>
            <h2 className="mt-1.5 font-display text-xl font-bold tracking-tight">
              {current.title}
            </h2>
            <p className="mt-1 max-w-md text-sm leading-relaxed text-white/80">
              {current.text}
            </p>
            <Link
              href={current.href}
              data-haptic
              className="mt-3.5 inline-flex items-center gap-1 text-sm font-semibold text-gold hover:underline underline-offset-4"
            >
              {current.cta} <ChevronRightIcon size={15} />
            </Link>
          </div>
          <div className="flex shrink-0 items-center justify-center">
            <LottiePlayer name={current.lottie} loop className="size-16 sm:size-24" />
          </div>
        </motion.div>
      </AnimatePresence>

      <div className="mt-2 flex items-center gap-1">
        {SLIDES.map((s, i) => (
          <button
            key={s.eyebrow}
            type="button"
            aria-label={`Highlight ${i + 1}: ${s.title}`}
            onClick={() => {
              vibrate("tap");
              setIndex(i);
            }}
            className="flex min-h-11 cursor-pointer items-center px-1"
          >
            <span
              className={`block h-1.5 rounded-full transition-all duration-300 ${
                index === i ? "w-8 bg-gold" : "w-2.5 bg-white/30 hover:bg-white/55"
              }`}
            />
          </button>
        ))}
      </div>
    </section>
  );
}
