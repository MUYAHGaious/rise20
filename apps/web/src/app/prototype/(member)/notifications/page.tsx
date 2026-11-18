import type { Metadata } from "next";
import { PageHeader, buttonSecondary, formatWhen } from "@/components/ui/layout";
import { notifications } from "@/prototype/fixtures";

export const metadata: Metadata = { title: "Notifications" };

export default function NotificationsPage() {
  const unread = notifications.filter((n) => !n.read).length;
  return (
    <>
      <PageHeader
        title="Notifications"
        intro={`${unread} unread`}
        action={
          <button type="button" className={buttonSecondary}>
            Mark all as read
          </button>
        }
      />
      <ul className="divide-y divide-line overflow-hidden rounded-card border border-line bg-panel">
        {notifications.map((n) => (
          <li key={n.id} className={`flex gap-3 p-4 ${n.read ? "" : "bg-panel-raised/50"}`}>
            <span aria-hidden="true" className={`mt-2 size-2.5 shrink-0 rounded-full ${n.read ? "bg-transparent" : "bg-gold"}`} />
            <div className="min-w-0 flex-1">
              <h2 className="font-semibold">
                {n.title}
                {n.read ? null : <span className="sr-only"> (unread)</span>}
              </h2>
              <p className="text-muted">{n.body}</p>
              <time dateTime={n.created_at} className="mt-1 block text-sm text-muted">
                {formatWhen(n.created_at)}
              </time>
            </div>
          </li>
        ))}
      </ul>
      <p className="mt-4 text-sm text-muted">
        Choose which notifications also arrive by email in Profile. Security notices are always sent.
      </p>
    </>
  );
}
