"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import type { components } from "@/lib/api/schema";
import { api, errorMessage } from "@/lib/api/client";
import { inputClass } from "@/components/ui/layout";

type ReviewType = components["schemas"]["ReviewType"];

const CATEGORIES = [
  ["harassment", "Harassment"],
  ["spam", "Spam"],
  ["inappropriate", "Inappropriate content"],
  ["privacy", "Shared private details"],
  ["other", "Something else"],
] as const;

/** Actions on another member's card: report, block, and (for staff) open a review. */
export function MemberActions({
  memberId,
  name,
  isSelf,
  reviewTypes,
  canOpenReviews,
}: {
  memberId: string;
  name: string;
  isSelf: boolean;
  reviewTypes: ReviewType[];
  canOpenReviews: boolean;
}) {
  const router = useRouter();
  const [panel, setPanel] = useState<"none" | "report" | "review">("none");
  const [status, setStatus] = useState<{ ok: boolean; text: string } | null>(null);
  const [category, setCategory] = useState<(typeof CATEGORIES)[number][0]>("harassment");
  const [details, setDetails] = useState("");
  const [reviewCode, setReviewCode] = useState(reviewTypes[0]?.code ?? "");

  if (isSelf) return null;

  async function block() {
    const { error } = await api.POST("/api/v1/blocks", { body: { member_id: memberId } });
    setStatus(error ? { ok: false, text: errorMessage(error) } : { ok: true, text: `You won’t see messages from ${name} any more. Undo this in Profile.` });
  }

  async function report() {
    const { error } = await api.POST("/api/v1/reports", {
      body: { target_type: "user", target_id: memberId, category, details: details.trim() || null },
    });
    setStatus(error ? { ok: false, text: errorMessage(error) } : { ok: true, text: "Thanks. A moderator will review your report." });
    if (!error) setPanel("none");
  }

  async function openReview() {
    const { error } = await api.POST("/api/v1/status-reviews", { body: { member_id: memberId, review_type_code: reviewCode } });
    setStatus(error ? { ok: false, text: errorMessage(error) } : { ok: true, text: "Review opened. It now appears in the reviewer’s queue." });
    if (!error) {
      setPanel("none");
      router.refresh();
    }
  }

  const chip = "min-h-11 rounded-full border border-line-strong px-4 text-sm font-semibold hover:bg-ink";
  return (
    <div className="mt-5 border-t border-line pt-4">
      <div className="flex flex-wrap gap-2">
        {canOpenReviews && reviewTypes.length > 0 ? (
          <button type="button" className={chip} aria-expanded={panel === "review"} onClick={() => setPanel(panel === "review" ? "none" : "review")}>
            Open a review
          </button>
        ) : null}
        <button type="button" className={chip} aria-expanded={panel === "report"} onClick={() => setPanel(panel === "report" ? "none" : "report")}>
          Report
        </button>
        <button type="button" className={`${chip} text-declined-text`} onClick={block}>
          Block
        </button>
      </div>

      {panel === "report" ? (
        <form
          className="mt-3 grid gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            void report();
          }}
        >
          <label htmlFor="report-category" className="text-sm font-medium">
            What’s wrong?
          </label>
          <select id="report-category" value={category} onChange={(e) => setCategory(e.target.value as typeof category)} className={inputClass}>
            {CATEGORIES.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
          <label htmlFor="report-details" className="text-sm font-medium">
            Details (optional)
          </label>
          <textarea id="report-details" rows={2} maxLength={1000} value={details} onChange={(e) => setDetails(e.target.value)} className={`${inputClass} py-3`} />
          <button type="submit" className="min-h-11 justify-self-start rounded-full bg-navy px-5 text-sm font-semibold text-white">
            Send report
          </button>
        </form>
      ) : null}

      {panel === "review" ? (
        <form
          className="mt-3 grid gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            void openReview();
          }}
        >
          <label htmlFor="review-type" className="text-sm font-medium">
            Review type
          </label>
          <select id="review-type" value={reviewCode} onChange={(e) => setReviewCode(e.target.value)} className={inputClass}>
            {reviewTypes.map((t) => (
              <option key={t.code} value={t.code}>
                {t.name}
              </option>
            ))}
          </select>
          <button type="submit" className="min-h-11 justify-self-start rounded-full bg-navy px-5 text-sm font-semibold text-white">
            Open review
          </button>
        </form>
      ) : null}

      {status ? (
        <p role="status" className={`mt-3 text-sm font-medium ${status.ok ? "text-success" : "text-declined-text"}`}>
          {status.text}
        </p>
      ) : null}
    </div>
  );
}
