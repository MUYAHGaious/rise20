import type { Metadata } from "next";
import { SupportForm } from "@/components/support/SupportForm";
import { Card, PageHeader, formatWhen } from "@/components/ui/layout";
import { requireMember } from "@/lib/api/server";

export const metadata: Metadata = { title: "Support" };

const HELP = [
  { q: "Who can see my phone number?", a: "Nobody, unless you choose to share it in Profile → Privacy. You can stop sharing at any time." },
  { q: "How do I invite someone?", a: "Open Invitations, tap Create link, then Copy. Each link works once and expires 6 hours after you create it." },
  { q: "Why can’t I create a second account?", a: "RISE 20 allows one account per device and per phone number. If you share a phone with family, contact support." },
  { q: "How do I report a message?", a: "Use the flag button next to the message in Board Chat. A moderator reviews every report." },
  { q: "How do levels change?", a: "Levels are updated by the RISE 20 team. Every change appears in My Journey." },
];

const STATUS: Record<string, string> = { open: "Open", in_progress: "In progress", resolved: "Resolved" };

export default async function SupportPage() {
  const { api } = await requireMember();
  const { data } = await api.GET("/api/v1/support/requests");
  return (
    <>
      <PageHeader title="Support" intro="Answers to common questions, or send us a message." />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Help centre">
          <div className="grid gap-2">
            {HELP.map((h) => (
              <details key={h.q} className="rounded-xl bg-ink px-4 py-3">
                <summary className="min-h-6 cursor-pointer font-medium">{h.q}</summary>
                <p className="mt-2 text-muted">{h.a}</p>
              </details>
            ))}
          </div>
        </Card>
        <Card title="Contact support">
          <SupportForm />
        </Card>
        {data && data.items.length > 0 ? (
          <Card title="Your requests" className="lg:col-span-2">
            <ul className="grid gap-2">
              {data.items.map((r) => (
                <li key={r.id} className="rounded-xl bg-ink px-4 py-3">
                  <p className="font-medium">
                    {r.subject} <span className="text-sm text-muted">· {STATUS[r.status] ?? r.status}</span>
                  </p>
                  <p className="text-sm text-muted">Sent {formatWhen(r.created_at)}</p>
                  {r.resolution_note ? <p className="mt-1">{r.resolution_note}</p> : null}
                </li>
              ))}
            </ul>
          </Card>
        ) : null}
      </div>
    </>
  );
}
