"use client";

import { useAutoAnimate } from "@formkit/auto-animate/react";
import { useEffect, useId, useRef, useState } from "react";
import type { MemberRef, MessageOut } from "@/lib/api/types";
import { formatWhen } from "@/components/ui/layout";
import { FlagIcon, SendIcon } from "@/components/ui/icons";

type Pending = MessageOut & { delivery?: "sending" | "failed" };

/**
 * Board chat (PRD §13). The message list is an ARIA log so screen readers
 * announce new messages politely. In the prototype, sent messages stay local.
 */
export function ChatRoom({ channelName, me, initial }: { channelName: string; me: MemberRef; initial: MessageOut[] }) {
  const [items, setItems] = useState<Pending[]>(initial);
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
    <section aria-labelledby={titleId} className="flex h-[calc(100dvh-11rem)] flex-col lg:h-[calc(100dvh-6rem)]">
      <header className="mb-3 flex items-center justify-between gap-3">
        <div>
          <h1 id={titleId} className="font-display text-2xl font-semibold">{channelName}</h1>
          <p className="text-sm text-muted">Private to members of your board and moderators</p>
        </div>
      </header>

      <div ref={list} role="log" aria-label={`Messages in ${channelName}`} tabIndex={0} className="flex-1 overflow-y-auto rounded-card border border-line bg-ink-deep/40 p-3 [overflow-anchor:auto]">
      <ol ref={animated} className="space-y-3">
        {items.map((m, i) => {
          const mine = m.sender.member_id === me.member_id;
          return (
            <li key={m.id}>
              {i === unreadFrom ? (
                <p className="my-2 flex items-center gap-3 text-xs font-semibold uppercase tracking-widest text-accent">
                  <span className="h-px flex-1 bg-gold/40" aria-hidden="true" />
                  New messages
                  <span className="h-px flex-1 bg-gold/40" aria-hidden="true" />
                </p>
              ) : null}
              <article className={`group flex gap-2.5 ${mine ? "flex-row-reverse" : ""}`}>
                <span aria-hidden="true" className="mt-0.5 grid size-9 shrink-0 place-items-center rounded-full border-2 border-gold/70 bg-navy text-xs font-bold text-gold-soft">
                  {m.sender.initials}
                </span>
                <div className={`max-w-[80%] rounded-2xl px-3.5 py-2 ${mine ? "rounded-tr-sm bg-gold/15" : "rounded-tl-sm bg-panel"}`}>
                  <p className="text-xs text-muted">
                    <span className="font-semibold text-fg">{mine ? "You" : m.sender.display_name}</span>
                    {" · "}
                    <time dateTime={m.created_at}>{formatWhen(m.created_at)}</time>
                    {m.edited_at ? " · edited" : ""}
                  </p>
                  {m.state === "visible" ? (
                    <p className="mt-0.5 break-words whitespace-pre-wrap">{m.body}</p>
                  ) : (
                    <p className="mt-0.5 text-sm italic text-muted">This message was deleted.</p>
                  )}
                </div>
                {!mine && m.state === "visible" ? (
                  <button type="button" className="grid size-11 shrink-0 place-items-center self-center rounded-full text-muted opacity-70 hover:bg-panel hover:text-fg focus-visible:opacity-100 group-hover:opacity-100" aria-label={`Report message from ${m.sender.display_name}`}>
                    <FlagIcon size={16} />
                  </button>
                ) : null}
              </article>
            </li>
          );
        })}
      </ol>
      </div>

      <form onSubmit={send} className="mt-3 flex items-end gap-2">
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
          placeholder={`Message ${channelName}`}
          className="max-h-40 min-h-12 flex-1 resize-none rounded-xl border border-line-strong bg-ink px-3.5 py-3 text-base text-fg placeholder:text-muted/70"
        />
        <button type="submit" disabled={!draft.trim()} className="grid size-12 shrink-0 place-items-center rounded-xl bg-gold text-navy hover:bg-gold-soft disabled:opacity-50" aria-label="Send message">
          <SendIcon />
        </button>
      </form>
    </section>
  );
}
