"use client";

import { Check, Copy } from "@phosphor-icons/react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import type { components } from "@/lib/api/schema";
import { api, errorMessage } from "@/lib/api/client";
import { Card, formatWhen } from "@/components/ui/layout";
import { LottiePlayer } from "@/components/ui/LottiePlayer";
import { InviteIcon } from "@/components/ui/icons";

type Invitation = components["schemas"]["InvitationOut"];

const STATUS = {
  active: { label: "Active", style: "bg-gold text-on-gold" },
  used: { label: "Used", style: "bg-surface text-fg ring-1 ring-success" },
  expired: { label: "Expired", style: "bg-ink text-muted ring-1 ring-line-strong" },
  revoked: { label: "Revoked", style: "bg-declined/10 text-declined-text ring-1 ring-declined" },
} as const;

/**
 * Create a link, then copy it (PRD §12). Each link works once and expires 6
 * hours after it is created. The full link is only shown right after creation,
 * because only its fingerprint is stored.
 */
export function InvitationManager({ initial }: { initial: Invitation[] }) {
  const router = useRouter();
  const [fresh, setFresh] = useState<{ url: string; expires: string } | null>(null);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function create() {
    setBusy(true);
    setError(null);
    setCopied(false);
    const { data, error: err } = await api.POST("/api/v1/invitations");
    setBusy(false);
    if (err || !data) {
      setError(errorMessage(err));
      return;
    }
    setFresh({ url: data.url, expires: data.expires_at });
    router.refresh();
  }

  async function copy() {
    if (!fresh) return;
    try {
      await navigator.clipboard.writeText(fresh.url);
      setCopied(true);
    } catch {
      setError("Couldn’t copy automatically. Select the link and copy it.");
    }
  }

  async function revoke(id: string) {
    const { error: err } = await api.POST("/api/v1/invitations/{invitation_id}/revoke", { params: { path: { invitation_id: id } } });
    if (err) setError(errorMessage(err));
    router.refresh();
  }

  return (
    <>
      <section className="mb-8">
        <div className="flex items-center justify-between gap-4">
          <div className="min-w-0">
            <h1 className="font-display text-2xl font-bold tracking-tight sm:text-3xl">Invite someone to join</h1>
            <p className="mt-2 max-w-md text-muted">Create a link, copy it and send it. It works once and expires 6 hours after you create it.</p>
          </div>
          <LottiePlayer name="deliver-message" loop className="h-20 w-32 shrink-0 sm:h-28 sm:w-48" />
        </div>

        {fresh ? (
          <div className="mt-5 grid max-w-xl gap-3">
            <label htmlFor="invite-link" className="text-sm font-semibold">
              Your new link (shown only now)
            </label>
            <div className="flex flex-col gap-2 sm:flex-row">
              <input
                id="invite-link"
                readOnly
                value={fresh.url}
                onFocus={(e) => e.currentTarget.select()}
                className="min-h-12 min-w-0 flex-1 rounded-full border border-line-strong bg-surface px-4 text-sm text-fg"
              />
              <button type="button" onClick={copy} className="inline-flex min-h-12 shrink-0 items-center justify-center gap-2 rounded-full bg-navy px-5 font-semibold text-white hover:bg-navy-2">
                {copied ? <Check size={18} weight="bold" aria-hidden /> : <Copy size={18} weight="bold" aria-hidden />}
                {copied ? "Copied" : "Copy"}
              </button>
            </div>
            <p className="text-sm text-muted">Expires {formatWhen(fresh.expires)} (Douala time).</p>
            <p role="status" className="sr-only">
              {copied ? "Link copied" : ""}
            </p>
          </div>
        ) : null}

        <button
          type="button"
          onClick={create}
          disabled={busy}
          className={`mt-5 inline-flex min-h-12 w-full items-center justify-center gap-2 rounded-full px-6 font-semibold sm:w-auto ${fresh ? "border border-line-strong text-fg hover:bg-ink" : "bg-navy text-white hover:bg-navy-2"}`}
        >
          <InviteIcon /> {busy ? "Creating…" : fresh ? "Create another link" : "Create link"}
        </button>
      </section>

      {error ? (
        <p role="alert" className="mb-4 rounded-2xl bg-declined/10 px-4 py-3 text-sm font-medium text-declined-text ring-1 ring-declined">
          {error}
        </p>
      ) : null}

      <Card title="Your links">
        {initial.length > 0 ? (
          <ul className="grid gap-3">
            {initial.map((l) => (
              <li key={l.id} className="flex flex-wrap items-center justify-between gap-3 border-b border-line py-3">
                <div>
                  <p className="font-medium">Created {formatWhen(l.created_at)}</p>
                  <p className="text-sm text-muted">
                    {l.status === "used" && l.used_at ? `Used ${formatWhen(l.used_at)}` : `${l.status === "active" ? "Expires" : "Expired"} ${formatWhen(l.expires_at)}`}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <span className={`rounded-full px-3 py-1 text-xs font-semibold ${STATUS[l.status].style}`}>{STATUS[l.status].label}</span>
                  {l.status === "active" ? (
                    <button type="button" onClick={() => revoke(l.id)} className="min-h-11 rounded-full px-4 text-sm font-semibold text-declined-text hover:bg-surface">
                      Revoke
                    </button>
                  ) : null}
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <div className="py-6 text-center">
            <LottiePlayer name="deliver-message" loop className="mx-auto h-24 w-44" />
            <p className="mt-2 text-muted">No links yet. Create one above.</p>
          </div>
        )}
      </Card>
      <p className="mt-4 text-sm text-muted">Inviting people is optional. It earns nothing and does not affect your level or position.</p>
    </>
  );
}
