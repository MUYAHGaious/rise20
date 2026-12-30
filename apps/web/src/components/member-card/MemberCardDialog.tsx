"use client";

import { useRouter } from "next/navigation";
import { motion } from "motion/react";
import { useEffect, useId, useRef, useState } from "react";
import type { components } from "@/lib/api/schema";
import type { MemberCard } from "@/lib/api/types";
import { MemberActions } from "./MemberActions";
import { api, errorMessage } from "@/lib/api/client";
import { buttonPrimary } from "@/components/ui/layout";

type ReviewType = components["schemas"]["ReviewType"];
type Gift = components["schemas"]["GiftOut"];
import { ROLE_LABEL, STATUS_LABEL } from "@/lib/board";
import { AvatarImage } from "@/components/ui/AvatarImage";
import { CrossIcon, LockIcon, MailIcon, MessageIcon, PhoneIcon } from "@/components/ui/icons";

/** The Legend's Confirm button: one tap seats the pending member for good. */
function ConfirmSeatButton({
  groupId,
  seatIndex,
  name,
}: {
  groupId: string | null;
  seatIndex: number;
  name: string;
}) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function confirm() {
    setBusy(true);
    setError(null);
    const { error: err } = groupId
      ? await api.POST("/api/v1/groups/{group_id}/seats/{seat_index}/confirm", {
          params: { path: { group_id: groupId, seat_index: String(seatIndex) } },
        })
      : await api.POST("/api/v1/groups/current/seats/{seat_index}/confirm", {
          params: { path: { seat_index: String(seatIndex) } },
        });
    setBusy(false);
    if (err) {
      setError(errorMessage(err));
      return;
    }
    router.refresh();
  }

  return (
    <div className="mt-4">
      <button type="button" disabled={busy} onClick={confirm} className={`${buttonPrimary} w-full`}>
        {busy ? "Confirming…" : `Confirm ${name} on the board`}
      </button>
      {error ? <p className="mt-2 text-sm text-declined-text">{error}</p> : null}
    </div>
  );
}

/** The Spark's Gifted button: creates a gift or re-alerts the Legend to confirm receipt. */
function MarkGiftedButton({
  groupId,
  existingGift,
}: {
  groupId: string;
  existingGift: Gift | null;
}) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function notifyLegend() {
    setBusy(true);
    setError(null);
    const { error: err } =
      existingGift && existingGift.status === "pending"
        ? await api.POST("/api/v1/gifts/{gift_id}/remind", {
            params: { path: { gift_id: existingGift.id } },
          })
        : await api.POST("/api/v1/gifts", { body: { group_id: groupId } });
    setBusy(false);
    if (err) {
      setError(errorMessage(err));
      return;
    }
    setSent(true);
    router.refresh();
  }

  return (
    <div className="mt-4">
      <button type="button" disabled={busy} onClick={notifyLegend} className={`${buttonPrimary} w-full`}>
        {busy ? "Alerting Legend…" : sent ? "Alert Legend again" : "Gifted"}
      </button>
      {sent ? (
        <p role="status" className="mt-2 text-sm font-medium text-success">
          Legend alerted! Once they confirm receipt, your seat will be confirmed automatically.
        </p>
      ) : existingGift?.status === "pending" ? (
        <p className="mt-2 text-xs text-muted">
          Tap Gifted once you have sent your gift to alert the Legend to confirm it.
        </p>
      ) : (
        <p className="mt-2 text-xs text-muted">
          Sent your gift to the Legend? Tap Gifted to alert them so they can confirm your seat.
        </p>
      )}
      {error ? <p className="mt-2 text-sm text-declined-text">{error}</p> : null}
    </div>
  );
}

/**
 * Member information card (PRD §7.2). Native modal <dialog>: the browser traps
 * focus and Escape closes it. Below 600 px it sits at the bottom of the screen
 * like a sheet; above, it is a centred window.
 */
export function MemberCardDialog({
  card,
  onClose,
  viewerId,
  reviewTypes = [],
  canOpenReviews = false,
  canConfirmSeat = false,
  groupId = null,
  seatIndex = null,
  myGift = null,
}: {
  card: MemberCard | null;
  onClose: () => void;
  viewerId?: string;
  reviewTypes?: ReviewType[];
  canOpenReviews?: boolean;
  /** True when the viewer is the Legend of this board (seat 1). */
  canConfirmSeat?: boolean;
  /** The board this member card belongs to. */
  groupId?: string | null;
  /** The seat index the card was opened from. */
  seatIndex?: number | null;
  /** The viewer's own active gift on this board, if any. */
  myGift?: Gift | null;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (card && !dialog.open) dialog.showModal();
    if (!card && dialog.open) dialog.close();
  }, [card]);

  const contact = card?.contact;
  const shared = contact ? [contact.phone, contact.whatsapp_url, contact.email].some(Boolean) : false;

  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onClose={onClose}
      onClick={(e) => {
        if (e.target === e.currentTarget) ref.current?.close();
      }}
      className="mt-auto mb-0 w-full max-w-full rounded-t-2xl border border-line bg-panel p-0 text-fg shadow-2xl sm:m-auto sm:max-w-md sm:rounded-2xl"
    >
      {card ? (
        <motion.div key={card.member_id} initial={{ y: 28, scale: 0.97 }} animate={{ y: 0, scale: 1 }} transition={{ type: "spring", stiffness: 420, damping: 32 }} className="p-5 pb-[max(1.25rem,env(safe-area-inset-bottom))]">
          <div className="flex items-start gap-4">
            <span className="grid size-16 shrink-0 place-items-center overflow-hidden rounded-full border-[3px] border-gold bg-navy text-xl font-semibold text-gold-soft" aria-hidden="true">
              <AvatarImage src={card.avatar_url} initials={card.initials} />
            </span>
            <div className="min-w-0 flex-1">
              <h2 id={titleId} className="font-display text-xl font-semibold leading-tight">
                {card.display_name}
              </h2>
              <p className="truncate text-sm text-muted">@{card.username}</p>
              <p className="mt-1 text-sm">
                {card.role ? ROLE_LABEL[card.role] : "Member"}
                {card.level ? <span className="text-muted"> · {card.level.display_name}</span> : null}
              </p>
            </div>
            <button
              type="button"
              autoFocus
              onClick={() => ref.current?.close()}
              className="-mt-1 -mr-1 grid size-11 shrink-0 place-items-center rounded-full text-muted hover:bg-panel-raised hover:text-fg"
              aria-label="Close member card"
            >
              <CrossIcon size={18} />
            </button>
          </div>

          <dl className="mt-5 grid grid-cols-2 gap-3 text-sm">
            <div className="border-t border-line pt-3">
              <dt className="text-xs text-muted">Board</dt>
              <dd className="mt-0.5">{card.group?.name ?? "Not assigned"}</dd>
            </div>
            <div className="border-t border-line pt-3">
              <dt className="text-xs text-muted">Status</dt>
              <dd className="mt-0.5">{card.seat_status ? STATUS_LABEL[card.seat_status] : "—"}</dd>
            </div>
            {card.country ? (
              <div className="col-span-2 border-t border-line pt-3">
                <dt className="text-xs text-muted">Country</dt>
                <dd className="mt-0.5">{card.country}</dd>
              </div>
            ) : null}
          </dl>

          <h3 className="mt-5 mb-2 font-display text-base font-semibold">Contact</h3>
          {shared && contact ? (
            <ul className="grid gap-2">
              {contact.whatsapp_url ? (
                <li>
                  <a href={contact.whatsapp_url} target="_blank" rel="noopener noreferrer" className="flex min-h-12 items-center gap-3 border-b border-line hover:text-accent">
                    <MessageIcon /> <span>Message on WhatsApp</span>
                  </a>
                </li>
              ) : null}
              {contact.phone ? (
                <li>
                  <a href={`tel:${contact.phone.replace(/\s+/g, "")}`} className="flex min-h-12 items-center gap-3 border-b border-line hover:text-accent">
                    <PhoneIcon /> <span>{contact.phone}</span>
                  </a>
                </li>
              ) : null}
              {contact.email ? (
                <li>
                  <a href={`mailto:${contact.email}`} className="flex min-h-12 items-center gap-3 border-b border-line hover:text-accent">
                    <MailIcon /> <span className="truncate">{contact.email}</span>
                  </a>
                </li>
              ) : null}
            </ul>
          ) : (
            <p className="flex items-center gap-3 border-t border-line py-3 text-sm text-muted">
              <LockIcon /> {card.display_name.split(" ")[0]} hasn’t shared contact details with you.
            </p>
          )}
          {groupId !== null &&
          card.member_id === viewerId &&
          seatIndex !== null &&
          seatIndex >= 8 &&
          card.seat_status === "pending" &&
          myGift?.status !== "confirmed" &&
          myGift?.status !== "disputed" ? (
            <MarkGiftedButton groupId={groupId} existingGift={myGift} />
          ) : null}
          {canConfirmSeat && seatIndex !== null && card.seat_status === "pending" ? (
            <ConfirmSeatButton
              groupId={groupId}
              seatIndex={seatIndex}
              name={card.display_name.split(" ")[0] ?? card.display_name}
            />
          ) : null}
          <MemberActions
            memberId={card.member_id}
            name={card.display_name.split(" ")[0] ?? card.display_name}
            isSelf={card.member_id === viewerId}
            reviewTypes={reviewTypes}
            canOpenReviews={canOpenReviews}
          />
        </motion.div>
      ) : null}
    </dialog>
  );
}
