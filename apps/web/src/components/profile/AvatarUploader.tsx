"use client";

import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { AvatarImage } from "@/components/ui/AvatarImage";
import { buttonSecondary } from "@/components/ui/layout";
import { api, errorMessage } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

type Me = components["schemas"]["Me"];

const MAX_SIZE_BYTES = 512 * 1024;
const TARGET_PX = 256;

async function cropToJpegBase64(file: File): Promise<string> {
  const objectUrl = URL.createObjectURL(file);
  try {
    const img = await new Promise<HTMLImageElement>((resolve, reject) => {
      const el = new Image();
      el.onload = () => resolve(el);
      el.onerror = () => reject(new Error("Could not read that image."));
      el.src = objectUrl;
    });
    const canvas = document.createElement("canvas");
    canvas.width = TARGET_PX;
    canvas.height = TARGET_PX;
    const ctx = canvas.getContext("2d");
    if (!ctx) throw new Error("Canvas is not supported in this browser.");
    const side = Math.min(img.naturalWidth, img.naturalHeight);
    const sx = (img.naturalWidth - side) / 2;
    const sy = (img.naturalHeight - side) / 2;
    ctx.fillStyle = "#12243f";
    ctx.fillRect(0, 0, TARGET_PX, TARGET_PX);
    ctx.drawImage(img, sx, sy, side, side, 0, 0, TARGET_PX, TARGET_PX);

    let dataUrl = canvas.toDataURL("image/jpeg", 0.85);
    let base64 = dataUrl.split(",", 2)[1] ?? "";
    if ((base64.length * 3) / 4 > MAX_SIZE_BYTES) {
      dataUrl = canvas.toDataURL("image/jpeg", 0.7);
      base64 = dataUrl.split(",", 2)[1] ?? "";
    }
    if (!base64 || (base64.length * 3) / 4 > MAX_SIZE_BYTES) {
      throw new Error("Image is too large. Choose a smaller photo.");
    }
    return base64;
  } finally {
    URL.revokeObjectURL(objectUrl);
  }
}

export function AvatarUploader({ me }: { me: Me }) {
  const router = useRouter();
  const inputRef = useRef<HTMLInputElement>(null);
  const [avatarUrl, setAvatarUrl] = useState<string | null>(me.avatar_url ?? null);
  const [busy, setBusy] = useState(false);
  const [state, setState] = useState<{ ok: boolean; text: string } | null>(null);

  async function onFile(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    if (!file.type.startsWith("image/")) {
      setState({ ok: false, text: "Choose an image file (JPEG, PNG, or WebP)." });
      return;
    }
    setBusy(true);
    setState(null);
    try {
      const dataBase64 = await cropToJpegBase64(file);
      const { data, error } = await api.PUT("/api/v1/me/avatar", {
        body: { content_type: "image/jpeg", data_base64: dataBase64 },
      });
      setBusy(false);
      if (error) {
        setState({ ok: false, text: errorMessage(error) });
        return;
      }
      setAvatarUrl(data?.avatar_url ?? null);
      setState({ ok: true, text: "Profile picture updated." });
      router.refresh();
    } catch (err) {
      setBusy(false);
      setState({
        ok: false,
        text: err instanceof Error ? err.message : "Could not upload that image.",
      });
    }
  }

  async function removePhoto() {
    setBusy(true);
    setState(null);
    const { data, error } = await api.DELETE("/api/v1/me/avatar");
    setBusy(false);
    if (error) {
      setState({ ok: false, text: errorMessage(error) });
      return;
    }
    setAvatarUrl(data?.avatar_url ?? null);
    setState({ ok: true, text: "Profile picture removed." });
    router.refresh();
  }

  return (
    <div className="flex flex-wrap items-center gap-4">
      <button
        type="button"
        disabled={busy}
        onClick={() => inputRef.current?.click()}
        aria-label="Change profile picture"
        className="group relative grid size-16 shrink-0 cursor-pointer place-items-center overflow-hidden rounded-full border-2 border-gold bg-navy font-display text-xl font-bold text-gold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold disabled:opacity-60"
      >
        <AvatarImage src={avatarUrl} initials={me.initials} />
      </button>
      <div className="grid gap-1.5">
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={busy}
            onClick={() => inputRef.current?.click()}
            className={buttonSecondary}
          >
            {busy ? "Saving…" : "Change photo"}
          </button>
          {avatarUrl ? (
            <button
              type="button"
              disabled={busy}
              onClick={() => void removePhoto()}
              className="inline-flex min-h-11 items-center rounded-full px-3 text-sm font-medium text-muted hover:text-declined-text disabled:opacity-60"
            >
              Remove
            </button>
          ) : null}
        </div>
        {state ? (
          <p role="status" className={`text-xs font-medium ${state.ok ? "text-success" : "text-declined-text"}`}>
            {state.text}
          </p>
        ) : (
          <p className="text-xs text-muted">Square-cropped automatically. JPEG, PNG, or WebP.</p>
        )}
      </div>
      <input
        ref={inputRef}
        type="file"
        accept="image/jpeg,image/png,image/webp,image/*"
        className="sr-only"
        onChange={(e) => void onFile(e)}
      />
    </div>
  );
}
