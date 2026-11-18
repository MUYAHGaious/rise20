import { useId } from "react";

/** Decorative drawing of the 15-position board (1, 2, 4, 8) in gold. Used on navy panels. */
export function BoardArt({ className = "" }: { className?: string }) {
  const id = useId();
  const gold = `url(#${id})`;
  const guides = [80, 240];
  const builders = [40, 120, 200, 280];
  const sparks = Array.from({ length: 8 }, (_, i) => 20 + i * 40);
  const open = new Set([2, 5]);
  return (
    <svg viewBox="0 0 320 196" className={className} aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id={id} x1="0" y1="0" x2="320" y2="196" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#e7c16f" />
          <stop offset="0.500" stopColor="#e7c16f" />
          <stop offset="1" stopColor="#e7c16f" />
        </linearGradient>
      </defs>
      <g fill="none" stroke={gold} strokeOpacity="0.400" strokeWidth="1.500" strokeLinecap="round">
        {guides.map((x) => (
          <path key={x} d={`M160 26V48H${x}V60`} />
        ))}
        {builders.map((x, i) => (
          <path key={x} d={`M${guides[Math.floor(i / 2)]} 84V98H${x}V110`} />
        ))}
        {sparks.map((x, i) => (
          <path key={x} d={`M${builders[Math.floor(i / 2)]} 130V146H${x}V160`} />
        ))}
      </g>
      <circle cx="160" cy="16" r="14" fill={gold} />
      {guides.map((x) => (
        <circle key={x} cx={x} cy="72" r="11.500" fill={gold} />
      ))}
      {builders.map((x) => (
        <circle key={x} cx={x} cy="120" r="9.500" fill={gold} />
      ))}
      {sparks.map((x, i) =>
        open.has(i) ? (
          <circle key={x} cx={x} cy="170" r="7" fill="none" stroke={gold} strokeWidth="1.500" strokeDasharray="2.500 3" />
        ) : (
          <circle key={x} cx={x} cy="170" r="8" fill={gold} />
        ),
      )}
    </svg>
  );
}
