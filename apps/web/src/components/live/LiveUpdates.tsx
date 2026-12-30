"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

/**
 * Listens to the API's live stream. New chat messages are announced to the
 * chat screen with a browser event; anything else (notifications, board
 * changes) refreshes the server-rendered parts of the page.
 */
export function LiveUpdates() {
  const router = useRouter();

  useEffect(() => {
    let source: EventSource | null = null;
    let lastChat: number | null = null;
    let lastUnread: number | null = null;
    let retry: ReturnType<typeof setTimeout> | undefined;

    function connect() {
      source = new EventSource("/api/v1/events");
      source.addEventListener("chat", (e) => {
        const seq = (JSON.parse((e as MessageEvent<string>).data) as { last_seq: number }).last_seq;
        if (lastChat !== null && seq !== lastChat) window.dispatchEvent(new CustomEvent("rise20:chat", { detail: seq }));
        lastChat = seq;
      });
      source.addEventListener("notifications", (e) => {
        const unread = (JSON.parse((e as MessageEvent<string>).data) as { unread: number }).unread;
        if (lastUnread !== null && unread !== lastUnread) router.refresh();
        lastUnread = unread;
      });
      source.addEventListener("signed_out", () => {
        source?.close();
        window.location.assign("/sign-in?notice=expired");
      });
      // EventSource gives up after an error response; check if the session expired before retrying.
      source.onerror = () => {
        source?.close();
        void fetch("/api/v1/me", { credentials: "same-origin" })
          .then((res) => {
            if (res.status === 401) {
              window.location.assign("/sign-in?notice=expired");
              return;
            }
            retry = setTimeout(connect, 5000);
          })
          .catch(() => {
            retry = setTimeout(connect, 5000);
          });
      };
    }

    connect();
    return () => {
      clearTimeout(retry);
      source?.close();
    };
  }, [router]);

  return null;
}
