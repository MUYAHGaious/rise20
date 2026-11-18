import type { Metadata } from "next";
import { Emblem } from "@/components/brand/Emblem";
import { Card, formatWhen } from "@/components/ui/layout";
import { InviteIcon } from "@/components/ui/icons";

export const metadata: Metadata = { title: "Invitations" };

const LINKS = [
  { id: "i1", status: "active", created: "2026-11-18T09:05:00Z", expires: "2026-11-18T15:05:00Z" },
  { id: "i2", status: "used", created: "2026-11-12T13:40:00Z", expires: "2026-11-12T19:40:00Z" },
  { id: "i3", status: "expired", created: "2026-11-08T08:00:00Z", expires: "2026-11-08T14:00:00Z" },
  { id: "i4", status: "revoked", created: "2026-11-03T17:20:00Z", expires: "2026-11-03T23:20:00Z" },
] as const;

const STATUS = {
  active: { label: "Active", style: "bg-gold text-on-gold" },
  used: { label: "Used", style: "bg-surface text-fg ring-1 ring-success" },
  expired: { label: "Expired", style: "bg-ink text-muted ring-1 ring-line-strong" },
  revoked: { label: "Revoked", style: "bg-declined/10 text-declined-text ring-1 ring-declined" },
} as const;

export default function InvitationsPage() {
  return (
    <>
      <h1 className="sr-only">Invitations</h1>
      <section className="gold-card relative mb-5 overflow-hidden rounded-[1.75rem] p-6 sm:p-8">
        <Emblem name="star" size={96} className="absolute -top-2 -right-2 opacity-90 sm:top-4 sm:right-6" />
        <p className="font-display text-2xl font-bold tracking-tight sm:text-3xl">Invite someone to join</p>
        <p className="mt-2 max-w-md text-white/80">Each link works once and expires after 6 hours. You can revoke a link at any time.</p>
        <button type="button" className="mt-5 inline-flex min-h-12 items-center gap-2 rounded-full bg-gold px-6 font-semibold text-on-gold hover:bg-gold-soft">
          <InviteIcon /> Create link
        </button>
      </section>

      <Card title="Your links">
        <ul className="grid gap-3">
          {LINKS.map((l) => (
            <li key={l.id} className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-ink px-4 py-3">
              <div>
                <p className="font-medium">Created {formatWhen(l.created)}</p>
                <p className="text-sm text-muted">
                  {l.status === "active" ? "Expires" : "Expired"} {formatWhen(l.expires)}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <span className={`rounded-full px-3 py-1 text-xs font-semibold ${STATUS[l.status].style}`}>{STATUS[l.status].label}</span>
                {l.status === "active" ? (
                  <button type="button" className="min-h-11 rounded-full px-4 text-sm font-semibold text-declined-text hover:bg-surface">
                    Revoke
                  </button>
                ) : null}
              </div>
            </li>
          ))}
        </ul>
      </Card>
      <p className="mt-4 text-sm text-muted">Inviting people is optional. It earns nothing and does not affect your level or position.</p>
    </>
  );
}
