"use client";

import { motion } from "motion/react";
import { useEffect, useId, useRef } from "react";
import type { components } from "@/lib/api/schema";
import type { MemberCard } from "@/lib/api/types";
import { MemberActions } from "./MemberActions";

type ReviewType = components["schemas"]["ReviewType"];
import { ROLE_LABEL, STATUS_LABEL } from "@/lib/board";
import { CrossIcon, LockIcon, MailIcon, MessageIcon, PhoneIcon } from "@/components/ui/icons";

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
}: {
  card: MemberCard | null;
  onClose: () => void;
  viewerId?: string;
  reviewTypes?: ReviewType[];
  canOpenReviews?: boolean;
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
            <span className="grid size-16 shrink-0 place-items-center rounded-full border-[3px] border-gold bg-navy text-xl font-semibold text-gold-soft" aria-hidden="true">
              {card.initials}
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
            <div className="rounded-xl bg-ink/60 p-3">
              <dt className="text-xs text-muted">Board</dt>
              <dd className="mt-0.5">{card.group?.name ?? "Not assigned"}</dd>
            </div>
            <div className="rounded-xl bg-ink/60 p-3">
              <dt className="text-xs text-muted">Status</dt>
              <dd className="mt-0.5">{card.seat_status ? STATUS_LABEL[card.seat_status] : "—"}</dd>
            </div>
            {card.country ? (
              <div className="col-span-2 rounded-xl bg-ink/60 p-3">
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
                  <a href={contact.whatsapp_url} target="_blank" rel="noopener noreferrer" className="flex min-h-12 items-center gap-3 rounded-xl bg-ink/60 px-4 hover:bg-ink">
                    <MessageIcon /> <span>Message on WhatsApp</span>
                  </a>
                </li>
              ) : null}
              {contact.phone ? (
                <li>
                  <a href={`tel:${contact.phone.replace(/\s+/g, "")}`} className="flex min-h-12 items-center gap-3 rounded-xl bg-ink/60 px-4 hover:bg-ink">
                    <PhoneIcon /> <span>{contact.phone}</span>
                  </a>
                </li>
              ) : null}
              {contact.email ? (
                <li>
                  <a href={`mailto:${contact.email}`} className="flex min-h-12 items-center gap-3 rounded-xl bg-ink/60 px-4 hover:bg-ink">
                    <MailIcon /> <span className="truncate">{contact.email}</span>
                  </a>
                </li>
              ) : null}
            </ul>
          ) : (
            <p className="flex items-center gap-3 rounded-xl bg-ink/60 px-4 py-3 text-sm text-muted">
              <LockIcon /> {card.display_name.split(" ")[0]} hasn’t shared contact details with you.
            </p>
          )}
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
