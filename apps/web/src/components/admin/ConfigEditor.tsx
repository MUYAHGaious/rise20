"use client";

import { useRouter } from "next/navigation";
import { useId, useState } from "react";
import { callApi } from "@/lib/api/client";
import { inputClass } from "@/components/ui/layout";

type ApiErrorShape = { error?: { message?: string } };

const TITLE: Record<string, { title: string; hint: string }> = {
  "registration.invitation_only": { title: "Sign-up by invitation only", hint: "When on, new accounts need a valid invitation link." },
  "registration.one_account_per_device": { title: "One account per device", hint: "When on, a device that already created an account can’t create another." },
  "invitations.expiry_hours": { title: "Invitation link lifetime (hours)", hint: "How long a new link works. Existing links keep their expiry." },
  "labels.roles": { title: "Seat role names", hint: "The names shown for each seat role." },
  "labels.levels": { title: "Level names", hint: "The names shown for each level." },
  "labels.seat_statuses": { title: "Seat status names", hint: "The words shown for each seat status." },
};

/** Edits one setting. Every change needs a reason and is written to the audit log. */
export function ConfigEditor({ configKey, value }: { configKey: string; value: unknown }) {
  const router = useRouter();
  const id = useId();
  const [state, setState] = useState<{ ok: boolean; text: string } | null>(null);
  const meta = TITLE[configKey] ?? { title: configKey, hint: "" };
  const labels = typeof value === "object" && value !== null ? (value as Record<string, string>) : null;
  return (
    <form
      className="grid gap-3"
      onSubmit={async (e) => {
        e.preventDefault();
        const data = new FormData(e.currentTarget);
        let next: unknown;
        if (typeof value === "boolean") next = data.get("value") === "on";
        else if (typeof value === "number") next = Number(data.get("value"));
        else if (labels) next = Object.fromEntries(Object.keys(labels).map((k) => [k, String(data.get(`label-${k}`) ?? "").trim()]));
        else next = String(data.get("value") ?? "");
        const result = await callApi("PUT", `/api/v1/admin/config/${encodeURIComponent(configKey)}`, { value: next, reason: String(data.get("reason") ?? "").trim() });
        const message = (result.data as ApiErrorShape | null)?.error?.message;
        setState(result.ok ? { ok: true, text: "Saved." } : { ok: false, text: message ?? "That didn’t work." });
        if (result.ok) router.refresh();
      }}
    >
      <div>
        <h3 className="font-semibold">{meta.title}</h3>
        {meta.hint ? <p className="text-sm text-muted">{meta.hint}</p> : null}
      </div>
      {typeof value === "boolean" ? (
        <label htmlFor={`${id}-v`} className="flex min-h-11 items-center gap-3">
          <input id={`${id}-v`} name="value" type="checkbox" defaultChecked={value} className="size-5 accent-gold" />
          <span className="text-sm font-medium">On</span>
        </label>
      ) : typeof value === "number" ? (
        <div>
          <label htmlFor={`${id}-v`} className="sr-only">
            {meta.title}
          </label>
          <input id={`${id}-v`} name="value" type="number" min={1} max={72} defaultValue={value} className={`${inputClass} max-w-32`} />
        </div>
      ) : labels ? (
        <div className="grid gap-2 sm:grid-cols-2">
          {Object.entries(labels).map(([k, v]) => (
            <div key={k}>
              <label htmlFor={`${id}-${k}`} className="mb-1 block text-xs text-muted">
                {k}
              </label>
              <input id={`${id}-${k}`} name={`label-${k}`} defaultValue={v} maxLength={40} required className={inputClass} />
            </div>
          ))}
        </div>
      ) : (
        <p className="text-sm text-muted">{JSON.stringify(value)}</p>
      )}
      <div>
        <label htmlFor={`${id}-r`} className="mb-1 block text-sm font-medium">
          Reason (kept in the audit log)
        </label>
        <input id={`${id}-r`} name="reason" required className={inputClass} />
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <button type="submit" className="inline-flex min-h-11 items-center rounded-full bg-navy px-5 text-sm font-semibold text-white hover:bg-navy-2">
          Save
        </button>
        {state ? (
          <p role="status" className={`text-sm font-medium ${state.ok ? "text-success" : "text-declined-text"}`}>
            {state.text}
          </p>
        ) : null}
      </div>
    </form>
  );
}
