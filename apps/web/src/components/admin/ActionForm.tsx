"use client";

import { useRouter } from "next/navigation";
import { useId, useState } from "react";
import { callApi } from "@/lib/api/client";
import { PasswordInput } from "@/components/ui/PasswordInput";
import { inputClass } from "@/components/ui/layout";

export type FieldSpec =
  | { name: string; label: string; type: "text" | "email" | "password" | "textarea" | "number" | "datetime-local"; required?: boolean; defaultValue?: string; placeholder?: string; hint?: string }
  | { name: string; label: string; type: "select"; options: { value: string; label: string }[]; required?: boolean; defaultValue?: string; hint?: string }
  | { name: string; label: string; type: "checkbox"; defaultValue?: boolean; hint?: string };

type ApiErrorShape = { error?: { message?: string; fields?: { field: string; message: string }[] } };

/**
 * A small form for one admin action: it sends the fields as JSON to an API
 * route, then refreshes the page. Most actions ask for a reason, which is kept
 * in the audit log.
 */
export function ActionForm({
  title,
  method = "POST",
  path,
  fields,
  extra,
  submitLabel,
  tone = "primary",
  done = "Done.",
  compact = false,
  onDone,
}: {
  title?: string;
  method?: "POST" | "PATCH" | "PUT" | "DELETE";
  path: string;
  fields: FieldSpec[];
  extra?: Record<string, unknown>;
  submitLabel: string;
  tone?: "primary" | "danger" | "quiet";
  done?: string;
  compact?: boolean;
  onDone?: (data: unknown) => void;
}) {
  const router = useRouter();
  const formId = useId();
  const [state, setState] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const style =
    tone === "danger"
      ? "bg-declined text-white hover:opacity-90"
      : tone === "quiet"
        ? "border border-line-strong text-fg hover:bg-ink"
        : "bg-navy text-white hover:bg-navy-2";
  return (
    <form
      className={compact ? "flex flex-wrap items-end gap-2" : "grid gap-3"}
      onSubmit={async (e) => {
        e.preventDefault();
        const data = new FormData(e.currentTarget);
        const body: Record<string, unknown> = { ...extra };
        for (const f of fields) {
          if (f.type === "checkbox") body[f.name] = data.get(f.name) === "on";
          else {
            const raw = String(data.get(f.name) ?? "").trim();
            if (raw === "" && !f.required) body[f.name] = null;
            else if (f.type === "number") body[f.name] = Number(raw);
            else if (f.type === "datetime-local") body[f.name] = raw ? new Date(raw).toISOString() : null;
            else body[f.name] = raw;
          }
        }
        setBusy(true);
        const result = await callApi(method, path, method === "DELETE" && fields.length === 0 ? undefined : body);
        setBusy(false);
        if (!result.ok) {
          const err = result.data as ApiErrorShape | null;
          const detail = err?.error?.fields?.map((x) => x.message).join(" ");
          setState({ ok: false, text: [err?.error?.message, detail].filter(Boolean).join(" ") || "That didn’t work. Try again." });
          return;
        }
        setState({ ok: true, text: done });
        if (fields.some((f) => f.type === "textarea")) e.currentTarget.reset();
        onDone?.(result.data);
        router.refresh();
      }}
    >
      {title ? <h3 className="font-display text-base font-semibold">{title}</h3> : null}
      {fields.map((f) => {
        const id = `${formId}-${f.name}`;
        return (
          <div key={f.name} className={compact ? "min-w-40 flex-1" : undefined}>
            {f.type === "checkbox" ? (
              <label htmlFor={id} className="flex min-h-11 items-center gap-3">
                <input id={id} name={f.name} type="checkbox" defaultChecked={f.defaultValue} className="size-5 accent-gold" />
                <span className="text-sm font-medium">{f.label}</span>
              </label>
            ) : (
              <>
                <label htmlFor={id} className="mb-1 block text-sm font-medium">
                  {f.label}
                </label>
                {f.type === "textarea" ? (
                  <textarea id={id} name={f.name} required={f.required} rows={2} defaultValue={f.defaultValue} placeholder={f.placeholder} className={`${inputClass} py-3`} />
                ) : f.type === "select" ? (
                  <select id={id} name={f.name} required={f.required} defaultValue={f.defaultValue} className={inputClass}>
                    {f.options.map((o) => (
                      <option key={o.value} value={o.value}>
                        {o.label}
                      </option>
                    ))}
                  </select>
                ) : f.type === "password" ? (
                  <PasswordInput id={id} name={f.name} required={f.required} defaultValue={f.defaultValue} placeholder={f.placeholder} autoComplete="new-password" />
                ) : (
                  <input id={id} name={f.name} type={f.type} required={f.required} defaultValue={f.defaultValue} placeholder={f.placeholder} className={inputClass} />
                )}
              </>
            )}
            {f.hint ? <p className="mt-1 text-xs text-muted">{f.hint}</p> : null}
          </div>
        );
      })}
      <div className="flex flex-wrap items-center gap-3">
        <button type="submit" disabled={busy} className={`inline-flex min-h-11 items-center rounded-full px-5 text-sm font-semibold disabled:opacity-60 ${style}`}>
          {busy ? "Working…" : submitLabel}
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

export const REASON: FieldSpec = { name: "reason", label: "Reason (kept in the audit log)", type: "textarea", required: true };
