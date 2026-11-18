import type { Metadata } from "next";
import Link from "next/link";
import { EmptyState, Skeleton } from "@/components/ui/EmptyState";
import { PageHeader, buttonPrimary, buttonSecondary } from "@/components/ui/layout";

export const metadata: Metadata = { title: "Empty and error states" };

/** Design reference: what each screen shows when there is nothing to show, while loading, and on failure. */
export default function StatesPage() {
  return (
    <>
      <PageHeader title="Empty, loading and error states" intro="What members see before there is data, while it loads, and when something fails." />
      <div className="grid gap-5 lg:grid-cols-2">
        <EmptyState
          emblem="genesis"
          title="You’re not on a board yet"
          text="The RISE 20 team places members on boards. You’ll get a notification as soon as you have a position."
          action={
            <Link href="/prototype/support" className={buttonSecondary}>
              Contact support
            </Link>
          }
        />
        <EmptyState emblem="chat" title="No messages yet" text="Say hello to your board. Messages you send here are private to its members." />
        <EmptyState emblem="bell" title="You’re all caught up" text="New notifications about your account, your board and your messages appear here." />
        <EmptyState
          emblem="star"
          title="No invitation links yet"
          text="Create a link to invite someone to join. Each link works once and expires after 6 hours."
          action={
            <button type="button" className={buttonPrimary}>
              Create link
            </button>
          }
        />
        <EmptyState
          tone="error"
          emblem="bell"
          title="We couldn’t load your board"
          text="Check your connection and try again. If it keeps happening, contact support."
          action={
            <button type="button" className={buttonPrimary}>
              Try again
            </button>
          }
        />
        <div role="status" aria-label="Loading example" className="grid content-start gap-3 rounded-[1.5rem] bg-surface p-5 ring-1 ring-navy/5">
          <Skeleton className="h-6 w-40" />
          <Skeleton className="h-14" />
          <Skeleton className="h-14" />
          <Skeleton className="h-14" />
        </div>
      </div>
    </>
  );
}
