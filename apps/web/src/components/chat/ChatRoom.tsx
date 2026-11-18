"use client";

import { useAutoAnimate } from "@formkit/auto-animate/react";
import { useEffect, useId, useRef, useState } from "react";
import type { MemberRef, MessageOut } from "@/lib/api/types";
import { formatWhen } from "@/components/ui/layout";
import { FlagIcon, LockIcon, SendIcon } from "@/components/ui/icons";

/**
 * Board chat (PRD §13). The message list is an ARIA log so screen readers
 * announce new messages politely. In the prototype, sent messages stay local.
 */
export function ChatRoom({ channelName, me, initial, members }: { channelName: string; me: MemberRef; initial: MessageOut[]; members: number }) {
  const [items, setItems] = useState<MessageOut[]>(initial);
  const [draft, setDraft] = useState("");
  const list = useRef<HTMLDivElement>(null);
  const titleId = useId();
  const [animated] = useAutoAnimate<HTMLOListElement>({ duration: 220 });
  const unreadFrom = initial.length - 2;

  useEffect(() => {
    const el = list.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [items.length]);

  function send(e: React.FormEvent) {
    e.preventDefault();
    const body = draft.trim();
    if (!body) return;
    const last = items[items.length - 1];
    setItems((prev) => [
      ...prev,
      {
        id: crypto.randomUUID(),
        seq: (last?.seq ?? 0) + 1,
        client_message_id: crypto.randomUUID(),
        sender: me,
        body,
        state: "visible",
        created_at: new Date().toISOString(),
        edited_at: null,
      },
    ]);
    setDraft("");
  }

  return (
    <section aria-labelledby={titleId} className="flex h-[calc(100dvh-12.5rem)] flex-col lg:h-[calc(100dvh-7rem)]">
      <header className="gold-card mb-3 flex items-center gap-4 rounded-[1.5rem] px-5 py-4">
        <div className="min-w-0 flex-1">
          <h1 id={titleId} className="truncate font-display text-xl font-bold tracking-tight">
            {channelName}
          </h1>
          <p className="flex items-center gap-1.5 text-sm text-white/75">
            <LockIcon size={15} /> {members} members, private to this board
          </p>
        </div>
        <span className="flex items-center gap-2 rounded-full bg-white/10 px-3 py-1 text-sm ring-1 ring-white/15">
          <span className="live-dot size-2 rounded-full bg-gold" aria-hidden="true" /> Live
        </span>
      </header>

      <div
        ref={list}
        role="log"
        aria-label={`Messages in ${channelName}`}
        tabIndex={0}
        className="flex-1 overflow-y-auto rounded-[1.5rem] bg-surface p-4 shadow-[0_10px_30px_-20px_rgb(16_27_48/0.35)] ring-1 ring-navy/5 [overflow-anchor:auto]"
      >
        <ol ref={animated} className="space-y-4">
          {items.map((m, i) => {
            const mine = m.sender.member_id === me.member_id;
            return (
              <li key={m.id}>
                {i === unreadFrom ? (
                  <p className="my-3 flex items-center gap-3 text-xs font-semibold text-accent">
                    <span className="h-px flex-1 bg-gold/60" aria-hidden="true" />
                    New messages
                    <span className="h-px flex-1 bg-gold/60" aria-hidden="true" />
                  </p>
                ) : null}
                <article className={`group flex items-end gap-2.5 ${mine ? "flex-row-reverse" : ""}`}>
                  {mine ? null : (
                    <span aria-hidden="true" className="grid size-9 shrink-0 place-items-center rounded-full bg-navy text-xs font-bold text-gold-soft ring-2 ring-gold/70">
                      {m.sender.initials}
                    </span>
                  )}
                  <div className={`max-w-[78%] px-4 py-2.5 ${mine ? "rounded-[1.25rem] rounded-br-md bg-navy text-white" : "rounded-[1.25rem] rounded-bl-md bg-ink"}`}>
                    {mine ? <span className="sr-only">You</span> : <p className="text-sm font-semibold">{m.sender.display_name}</p>}
                    {m.state === "visible" ? (
                      <p className="break-words whitespace-pre-wrap">{m.body}</p>
                    ) : (
                      <p className={`text-sm italic ${mine ? "text-white/75" : "text-muted"}`}>This message was deleted.</p>
                    )}
                    <p className={`mt-1 text-xs ${mine ? "text-white/75" : "text-muted"}`}>
                      <time dateTime={m.created_at}>{formatWhen(m.created_at)}</time>
                      {m.edited_at ? ", edited" : ""}
                    </p>
                  </div>
                  {!mine && m.state === "visible" ? (
                    <button
                      type="button"
                      className="grid size-11 shrink-0 place-items-center rounded-full text-muted hover:bg-ink hover:text-fg"
                      aria-label={`Report message from ${m.sender.display_name}`}
                    >
                      <FlagIcon size={18} />
                    </button>
                  ) : null}
                </article>
              </li>
            );
          })}
        </ol>
      </div>

      <form onSubmit={send} className="mt-3 flex items-end gap-2 rounded-[1.75rem] bg-surface p-2 shadow-[0_10px_30px_-20px_rgb(16_27_48/0.35)] ring-1 ring-navy/10">
        <label htmlFor="chat-draft" className="sr-only">
          Message
        </label>
        <textarea
          id="chat-draft"
          rows={1}
          maxLength={2000}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              e.currentTarget.form?.requestSubmit();
            }
          }}
          placeholder="Write a message"
          className="max-h-40 min-h-12 flex-1 resize-none rounded-[1.25rem] bg-transparent px-4 py-3 text-base text-fg placeholder:text-muted"
        />
        <button type="submit" disabled={!draft.trim()} className="grid size-12 shrink-0 place-items-center rounded-full bg-navy text-gold hover:bg-navy-2 disabled:opacity-40" aria-label="Send message">
          <SendIcon />
        </button>
      </form>
    </section>
  );
}
