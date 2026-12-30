"use client";

import { useAutoAnimate } from "@formkit/auto-animate/react";
import { useCallback, useEffect, useId, useRef, useState } from "react";
import type { MemberRef, MessageOut } from "@/lib/api/types";
import { api, errorMessage } from "@/lib/api/client";
import { AvatarImage } from "@/components/ui/AvatarImage";
import { LottiePlayer } from "@/components/ui/LottiePlayer";
import { formatWhen } from "@/components/ui/layout";
import { CrossIcon, FlagIcon, LockIcon, SendIcon } from "@/components/ui/icons";

type Local = MessageOut & { delivery?: "sending" | "failed" };

/**
 * Board chat (PRD §13). Messages are ordered by the server's sequence number.
 * New ones arrive through the live stream (see LiveUpdates); after a dropped
 * connection the room catches up from its last known number. A failed send can
 * be retried without creating a duplicate.
 */
export function ChatRoom({
  channelId,
  channelName,
  me,
  initial,
  hasMore,
  members,
  lastReadBefore,
}: {
  channelId: string;
  channelName: string;
  me: MemberRef;
  initial: MessageOut[];
  hasMore: boolean;
  members: number;
  lastReadBefore: number;
}) {
  const [items, setItems] = useState<Local[]>(initial);
  const [more, setMore] = useState(hasMore);
  const [draft, setDraft] = useState("");
  const [notice, setNotice] = useState<string | null>(null);
  const list = useRef<HTMLDivElement>(null);
  const titleId = useId();
  const [animated] = useAutoAnimate<HTMLOListElement>({ duration: 220 });
  const lastSeq = useRef(initial.at(-1)?.seq ?? 0);

  const markRead = useCallback(
    (seq: number) => {
      if (seq > 0) void api.POST("/api/v1/channels/{channel_id}/read", { params: { path: { channel_id: channelId } }, body: { last_read_seq: seq } });
    },
    [channelId],
  );

  const catchUp = useCallback(async () => {
    const { data } = await api.GET("/api/v1/channels/{channel_id}/messages", {
      params: { path: { channel_id: channelId }, query: { after_seq: lastSeq.current, limit: 100 } },
    });
    if (!data || data.items.length === 0) return;
    lastSeq.current = data.items.at(-1)?.seq ?? lastSeq.current;
    setItems((prev) => {
      const known = new Set(prev.map((m) => m.id));
      return [...prev, ...data.items.filter((m) => !known.has(m.id))];
    });
    markRead(lastSeq.current);
  }, [channelId, markRead]);

  useEffect(() => {
    markRead(lastSeq.current);
    const onLive = () => void catchUp();
    window.addEventListener("rise20:chat", onLive);
    window.addEventListener("online", onLive);
    return () => {
      window.removeEventListener("rise20:chat", onLive);
      window.removeEventListener("online", onLive);
    };
  }, [catchUp, markRead]);

  useEffect(() => {
    const el = list.current;
    if (el && el.scrollHeight - el.scrollTop - el.clientHeight < 240) el.scrollTop = el.scrollHeight;
  }, [items.length]);

  async function deliver(message: Local) {
    setItems((prev) => prev.map((m) => (m.id === message.id ? { ...m, delivery: "sending" } : m)));
    const { data, error } = await api.POST("/api/v1/channels/{channel_id}/messages", {
      params: { path: { channel_id: channelId } },
      body: { client_message_id: message.client_message_id ?? message.id, body: message.body ?? "" },
    });
    if (error || !data) {
      setItems((prev) => prev.map((m) => (m.id === message.id ? { ...m, delivery: "failed" } : m)));
      setNotice(errorMessage(error, "Your message didn’t send. Check your connection and tap Retry."));
      return;
    }
    lastSeq.current = Math.max(lastSeq.current, data.seq);
    setItems((prev) => {
      const without = prev.filter((m) => m.id !== message.id && m.id !== data.id);
      return [...without, data].sort((x, y) => x.seq - y.seq);
    });
  }

  function send(e: React.FormEvent) {
    e.preventDefault();
    const body = draft.trim();
    if (!body) return;
    const id = crypto.randomUUID();
    const pending: Local = {
      id,
      seq: Number.MAX_SAFE_INTEGER,
      client_message_id: id,
      sender: me,
      body,
      state: "visible",
      created_at: new Date().toISOString(),
      edited_at: null,
      delivery: "sending",
    };
    setItems((prev) => [...prev, pending]);
    setDraft("");
    setNotice(null);
    void deliver(pending);
  }

  async function loadOlder() {
    const first = items.find((m) => !m.delivery)?.seq;
    if (!first) return;
    const { data } = await api.GET("/api/v1/channels/{channel_id}/messages", {
      params: { path: { channel_id: channelId }, query: { before_seq: first, limit: 50 } },
    });
    if (!data) return;
    setMore(data.has_more);
    setItems((prev) => [...data.items, ...prev]);
  }

  async function remove(id: string) {
    const { error } = await api.DELETE("/api/v1/messages/{message_id}", { params: { path: { message_id: id } } });
    if (error) {
      setNotice(errorMessage(error));
      return;
    }
    setItems((prev) => prev.map((m) => (m.id === id ? { ...m, state: "deleted", body: null } : m)));
  }

  async function report(m: MessageOut) {
    const { error } = await api.POST("/api/v1/messages/{message_id}/report", { params: { path: { message_id: m.id } }, body: { category: "other", details: null } });
    setNotice(error ? errorMessage(error) : `Thanks. A moderator will review the message from ${m.sender.display_name}.`);
  }

  return (
    <section aria-labelledby={titleId} className="flex h-[calc(100dvh-12.5rem)] flex-col lg:h-[calc(100dvh-7rem)]">
      <header className="flex items-center gap-3 border-b border-line pb-4">
        <LottiePlayer name="group-chat" loop className="size-10 shrink-0" />
        <div className="min-w-0 flex-1">
          <h1 id={titleId} className="truncate font-display text-xl font-bold tracking-tight">
            {channelName}
          </h1>
          <p className="flex items-center gap-1.5 text-sm text-muted">
            <LockIcon size={15} /> {members} members, private to this board
          </p>
        </div>
        <span className="flex items-center gap-2 rounded-full px-3 py-1 text-sm ring-1 ring-line">
          <span className="live-dot size-2 rounded-full bg-gold" aria-hidden="true" /> Live
        </span>
      </header>

      <div
        ref={list}
        role="log"
        aria-label={`Messages in ${channelName}`}
        tabIndex={0}
        className="flex-1 overflow-y-auto py-4 [overflow-anchor:auto]"
      >
        {more ? (
          <button type="button" onClick={loadOlder} className="mx-auto mb-3 block min-h-11 rounded-full px-4 text-sm font-semibold text-accent hover:bg-ink">
            Show earlier messages
          </button>
        ) : null}
        {items.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-10 text-center">
            <LottiePlayer name="say-hi" loop className="mx-auto h-36 w-48" />
            <p className="mt-2 text-muted">No messages yet. Say hello to your board.</p>
          </div>
        ) : null}
        <ol ref={animated} className="space-y-4">
          {items.map((m, i) => {
            const mine = m.sender.member_id === me.member_id;
            const firstUnread = !mine && m.seq > lastReadBefore && (i === 0 || (items[i - 1]?.seq ?? 0) <= lastReadBefore);
            return (
              <li key={m.id}>
                {firstUnread ? (
                  <p className="my-3 flex items-center gap-3 text-xs font-semibold text-accent">
                    <span className="h-px flex-1 bg-gold/60" aria-hidden="true" />
                    New messages
                    <span className="h-px flex-1 bg-gold/60" aria-hidden="true" />
                  </p>
                ) : null}
                <article className={`group flex items-end gap-2.5 ${mine ? "flex-row-reverse" : ""}`}>
                  {mine ? null : (
                    <span aria-hidden="true" className="grid size-9 shrink-0 place-items-center overflow-hidden rounded-full bg-navy text-xs font-bold text-gold-soft ring-2 ring-gold/70">
                      <AvatarImage src={m.sender.avatar_url} initials={m.sender.initials} />
                    </span>
                  )}
                  <div className={`max-w-[85%] px-4 py-2.5 sm:max-w-[78%] ${mine ? "rounded-[1.25rem] rounded-br-md bg-navy text-white" : "rounded-[1.25rem] rounded-bl-md bg-ink"}`}>
                    {mine ? <span className="sr-only">You</span> : <p className="text-sm font-semibold">{m.sender.display_name}</p>}
                    {m.state === "visible" ? (
                      <p className="break-words whitespace-pre-wrap">{m.body}</p>
                    ) : (
                      <p className={`text-sm italic ${mine ? "text-white/75" : "text-muted"}`}>{m.state === "hidden" ? "Hidden by a moderator." : "This message was deleted."}</p>
                    )}
                    <p className={`mt-1 text-xs ${mine ? "text-white/75" : "text-muted"}`}>
                      {m.delivery === "sending" ? (
                        "Sending…"
                      ) : m.delivery === "failed" ? (
                        <button type="button" onClick={() => void deliver(m)} className="font-semibold underline">
                          Not sent. Retry
                        </button>
                      ) : (
                        <>
                          <time dateTime={m.created_at}>{formatWhen(m.created_at)}</time>
                          {m.edited_at ? ", edited" : ""}
                        </>
                      )}
                    </p>
                  </div>
                  {m.state === "visible" && !m.delivery ? (
                    mine ? (
                      <button type="button" onClick={() => void remove(m.id)} className="grid size-11 shrink-0 place-items-center rounded-full text-muted hover:bg-ink hover:text-fg" aria-label="Delete your message">
                        <CrossIcon size={16} />
                      </button>
                    ) : (
                      <button type="button" onClick={() => void report(m)} className="grid size-11 shrink-0 place-items-center rounded-full text-muted hover:bg-ink hover:text-fg" aria-label={`Report message from ${m.sender.display_name}`}>
                        <FlagIcon size={18} />
                      </button>
                    )
                  ) : null}
                </article>
              </li>
            );
          })}
        </ol>
      </div>

      {notice ? (
        <p role="status" className="mt-2 text-sm font-medium text-muted">
          {notice}
        </p>
      ) : null}

      <form onSubmit={send} className="flex items-end gap-2 border-t border-line pt-3">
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
          className="max-h-40 min-h-12 flex-1 resize-none rounded-[1.25rem] border border-line-strong bg-surface px-4 py-3 text-base text-fg placeholder:text-muted"
        />
        <button type="submit" disabled={!draft.trim()} className="grid size-12 shrink-0 place-items-center rounded-full bg-navy text-gold hover:bg-navy-2 disabled:opacity-40" aria-label="Send message">
          <SendIcon />
        </button>
      </form>
    </section>
  );
}
