"use client";

import { useEffect, useRef } from "react";

export type LottieName =
  | "trophy"
  | "medal"
  | "loader"
  | "constellation"
  | "welcome"
  | "isometric-blocks"
  | "dollar-chest"
  | "coins"
  | "say-hi"
  | "group-chat"
  | "deliver-message"
  | "security-shield";

/**
 * Plays a Lottie animation from /public/lottie. The player is loaded only
 * when one is shown, so it adds nothing to pages without animation. Under
 * "reduce motion" it shows the final frame, still.
 */
export function LottiePlayer({
  name,
  loop = false,
  className = "",
  label,
}: {
  name: LottieName;
  loop?: boolean;
  className?: string;
  label?: string;
}) {
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let cancelled = false;
    let destroy: (() => void) | undefined;
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    void (async () => {
      const [{ default: lottie }, data] = await Promise.all([
        import("lottie-web/build/player/lottie_light"),
        fetch(`/lottie/${name}.json`)
          .then((r) => (r.ok ? (r.json() as Promise<object>) : null))
          .catch(() => null),
      ]);
      if (cancelled || !box.current || !data) return;
      const anim = lottie.loadAnimation({
        container: box.current,
        renderer: "svg",
        loop: loop && !still,
        autoplay: !still,
        animationData: data,
        rendererSettings: { preserveAspectRatio: "xMidYMid meet" },
      });
      if (still) anim.goToAndStop(anim.totalFrames - 1, true);
      destroy = () => anim.destroy();
    })();
    return () => {
      cancelled = true;
      destroy?.();
    };
  }, [name, loop]);

  return <div ref={box} role={label ? "img" : undefined} aria-label={label} aria-hidden={label ? undefined : true} className={className} />;
}
