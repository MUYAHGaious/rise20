"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { api, errorMessage } from "@/lib/api/client";
import { LottiePlayer } from "@/components/ui/LottiePlayer";
import { buttonPrimary, inputClass, labelClass } from "@/components/ui/layout";

/** Contact support. Visitors (for example someone refused at sign-up) add an email address. */
export function SupportForm({ visitor = false }: { visitor?: boolean }) {
  const router = useRouter();
  const [state, setState] = useState<{ ok: boolean; text: string } | null>(null);
  return (
    <form
      className="grid gap-4"
      onSubmit={async (e) => {
        e.preventDefault();
        const form = e.currentTarget;
        const data = new FormData(form);
        const { error } = await api.POST("/api/v1/support/requests", {
          body: {
            category: String(data.get("category")) as "account" | "technical" | "privacy" | "other",
            subject: String(data.get("subject") ?? "").trim(),
            body: String(data.get("body") ?? "").trim(),
            contact_email: visitor ? String(data.get("email") ?? "").trim() || null : null,
          },
        });
        setState(error ? { ok: false, text: errorMessage(error, "Check the fields and try again.") } : { ok: true, text: "Sent. We’ll reply as soon as we can." });
        if (!error) {
          form.reset();
          router.refresh();
        }
      }}
    >
      {visitor ? (
        <div>
          <label htmlFor="support-email" className={labelClass}>
            Your email
          </label>
          <input id="support-email" name="email" type="email" required autoComplete="email" className={inputClass} />
        </div>
      ) : null}
      <div>
        <label htmlFor="support-category" className={labelClass}>
          Topic
        </label>
        <select id="support-category" name="category" className={inputClass} defaultValue="account">
          <option value="account">My account</option>
          <option value="technical">Something isn’t working</option>
          <option value="privacy">Privacy</option>
          <option value="other">Something else</option>
        </select>
      </div>
      <div>
        <label htmlFor="support-subject" className={labelClass}>
          Subject
        </label>
        <input id="support-subject" name="subject" required minLength={3} maxLength={120} className={inputClass} />
      </div>
      <div>
        <label htmlFor="support-body" className={labelClass}>
          Message
        </label>
        <textarea id="support-body" name="body" required minLength={10} rows={5} className={`${inputClass} py-3`} maxLength={4000} />
      </div>
      <button type="submit" className={buttonPrimary}>
        Send
      </button>
      {state ? (
        state.ok ? (
          <div
            role="status"
            className="flex items-center gap-3 rounded-2xl bg-success/10 px-4 py-2 text-sm font-medium text-success"
          >
            <LottiePlayer name="deliver-message" loop className="h-14 w-24 shrink-0" />
            <p>{state.text}</p>
          </div>
        ) : (
          <p role="status" className="text-sm font-medium text-declined-text">
            {state.text}
          </p>
        )
      ) : null}
    </form>
  );
}
