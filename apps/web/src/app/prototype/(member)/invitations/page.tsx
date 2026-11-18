import type { Metadata } from "next";
import { Card, PageHeader, buttonPrimary, formatWhen } from "@/components/ui/layout";
import { InviteIcon } from "@/components/ui/icons";

export const metadata: Metadata = { title: "Invitations" };

const LINKS = [
  { id: "i1", status: "active", created: "2026-11-18T09:05:00Z", expires: "2026-11-18T15:05:00Z" },
  { id: "i2", status: "used", created: "2026-11-12T13:40:00Z", expires: "2026-11-12T19:40:00Z" },
  { id: "i3", status: "expired", created: "2026-11-08T08:00:00Z", expires: "2026-11-08T14:00:00Z" },
  { id: "i4", status: "revoked", created: "2026-11-03T17:20:00Z", expires: "2026-11-03T23:20:00Z" },
] as const;

const STATUS_STYLE = {
  active: "border-gold text-accent",
  used: "border-success text-success",
  expired: "border-open text-muted",
  revoked: "border-declined text-declined-text",
} as const;

export default function InvitationsPage() {
  return (
    <>
      <PageHeader
        title="Invitations"
        intro="Invite someone to join the community. Each link works once and expires after 6 hours."
        action={
          <button type="button" className={buttonPrimary}>
            <InviteIcon /> Create link
          </button>
        }
      />
      <Card title="Your links">
        <ul className="divide-y divide-line">
          {LINKS.map((l) => (
            <li key={l.id} className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
              <div>
                <p>Created {formatWhen(l.created)}</p>
                <p className="text-sm text-muted">
                  {l.status === "active" ? "Expires" : "Expired"} {formatWhen(l.expires)}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <span className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold capitalize ${STATUS_STYLE[l.status]}`}>
                  {l.status}
                </span>
                {l.status === "active" ? (
                  <button type="button" className="min-h-11 rounded-lg px-3 text-sm font-semibold text-declined-text hover:bg-ink">
                    Revoke
                  </button>
                ) : null}
              </div>
            </li>
          ))}
        </ul>
      </Card>
      <p className="mt-4 text-sm text-muted">
        Inviting people is optional. It earns nothing and does not affect your level or position.
      </p>
    </>
  );
}
