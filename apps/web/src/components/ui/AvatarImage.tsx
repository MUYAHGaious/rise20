/* eslint-disable @next/next/no-img-element */
"use client";

import { useState } from "react";

/**
 * Renders a member's profile picture when available, falling back cleanly to
 * their initials if no image is set or if loading fails.
 */
export function AvatarImage({
  src,
  initials,
  className = "",
}: {
  src?: string | null;
  initials: string;
  className?: string;
}) {
  const [failedSrc, setFailedSrc] = useState<string | null>(null);
  if (!src || failedSrc === src) {
    return <span className={className}>{initials}</span>;
  }
  return (
    <img
      src={src}
      alt=""
      onError={() => setFailedSrc(src)}
      className="size-full object-cover"
    />
  );
}
