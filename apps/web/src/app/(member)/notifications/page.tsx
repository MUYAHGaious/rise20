import type { Metadata } from "next";
import { Emblem, type EmblemName } from "@/components/brand/Emblem";
import { MarkAllRead } from "@/components/notifications/MarkAllRead";
import { EmptyState } from "@/components/ui/EmptyState";
import { PageHeader, formatWhen } from "@/components/ui/layout";
import { requireMember } from "@/lib/api/server";

export const metadata: Metadata = { title: "Notifications" };

const EMBLEM: Record<string, EmblemName> = {
  "review.confirmed": "confirmed",
  "review.declined": "bell",
  "group.assigned": "star",
  "group.vacated": "bell",
  "level.updated": "ascend",
  "security.new_sign_in": "bell",
  "account.status": "bell",
  announcement: "star",
  "invitation.used": "star",
  "moderation.outcome": "bell",
  "report.outcome": "confirmed",
};

export default async function NotificationsPage() {
  const { api } = await requireMember();
  const { data } = await api.GET("/api/v1/notifications", { params: { query: { limit: 50 } } });
  const items = data?.items ?? [];
  const unread = items.filter((n) => !n.read);
  const earlier = items.filter((n) => n.read);
  const groups = [
    { title: "New", items: unread },
    { title: "Earlier", items: earlier },
  ].filter((g) => g.items.length > 0);
  return (
    <>
      <PageHeader
        title="Notifications"
        intro={(data?.unread_count ?? 0) > 0 ? `You have ${data?.unread_count} unread.` : "You’re all caught up."}
        action={(data?.unread_count ?? 0) > 0 ? <MarkAllRead /> : undefined}
      />
      {groups.length === 0 ? (
        <EmptyState emblem="bell" title="You’re all caught up" text="New notifications about your account, your board and your messages appear here." />
      ) : (
        <div className="grid gap-6">
          {groups.map((g) => (
            <section key={g.title} aria-label={g.title}>
              <h2 className="mb-3 font-display text-lg font-semibold tracking-tight">{g.title}</h2>
              <ul className="grid gap-3">
                {g.items.map((n) => (
                  <li
                    key={n.id}
                    className={`flex items-start gap-4 rounded-[1.5rem] p-4 ring-1 ${n.read ? "bg-surface/70 ring-navy/5" : "bg-surface shadow-[0_10px_30px_-20px_rgb(16_27_48/0.35)] ring-gold"}`}
                  >
                    <Emblem name={EMBLEM[n.event_type] ?? "bell"} size={44} dim={n.read} />
                    <div className="min-w-0 flex-1">
                      <h3 className="font-semibold">
                        {n.title}
                        {n.read ? null : <span className="sr-only"> (unread)</span>}
                      </h3>
                      <p className="text-muted">{n.body}</p>
                      <time dateTime={n.created_at} className="mt-1 block text-sm text-muted">
                        {formatWhen(n.created_at)}
                      </time>
                    </div>
                    {n.read ? null : <span aria-hidden="true" className="mt-2 size-2.5 shrink-0 rounded-full bg-gold ring-2 ring-navy" />}
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </div>
      )}
      <p className="mt-6 text-sm text-muted">Choose which notifications also arrive by email in Profile. Security notices are always sent.</p>
    </>
  );
}
