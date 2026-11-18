"use client";

import { useState } from "react";
import type { PrivacySettings, Visibility } from "@/lib/api/types";
import { buttonPrimary } from "@/components/ui/layout";

const OPTIONS: { value: Visibility; label: string }[] = [
  { value: "private", label: "Only me" },
  { value: "group", label: "My board" },
  { value: "members", label: "All members" },
];

const FIELDS: { key: "phone" | "whatsapp" | "email" | "country"; label: string; hint: string }[] = [
  { key: "phone", label: "Phone number", hint: "Lets others call you." },
  { key: "whatsapp", label: "WhatsApp", hint: "Shows a “Message on WhatsApp” button on your card." },
  { key: "email", label: "Email address", hint: "Shown on your member card." },
  { key: "country", label: "Country", hint: "Shown on your member card and in the directory." },
];

/** Consent-based contact sharing (PRD §7.2, §19). Every field starts at "Only me". */
export function PrivacyForm({ initial }: { initial: PrivacySettings }) {
  const [value, setValue] = useState(initial);
  const [saved, setSaved] = useState(false);

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        setSaved(true);
      }}
      className="grid gap-5"
    >
      {FIELDS.map((f) => (
        <fieldset key={f.key}>
          <legend className="font-medium">{f.label}</legend>
          <p className="mb-2 text-sm text-muted">{f.hint}</p>
          <div className="grid grid-cols-3 gap-1 rounded-xl border border-line-strong p-1">
            {OPTIONS.map((o) => {
              const id = `${f.key}-${o.value}`;
              const checked = value[f.key] === o.value;
              return (
                <label
                  key={o.value}
                  htmlFor={id}
                  className={`relative flex min-h-11 cursor-pointer items-center justify-center rounded-lg px-2 text-center text-sm font-medium has-focus-visible:outline-3 has-focus-visible:outline-gold ${
                    checked ? "bg-gold text-ink" : "text-muted hover:text-white"
                  }`}
                >
                  <input
                    id={id}
                    type="radio"
                    name={f.key}
                    value={o.value}
                    checked={checked}
                    onChange={() => {
                      setSaved(false);
                      setValue((v) => ({ ...v, [f.key]: o.value }));
                    }}
                    className="sr-only"
                  />
                  {o.label}
                </label>
              );
            })}
          </div>
        </fieldset>
      ))}

      <label className="flex min-h-11 cursor-pointer items-center justify-between gap-4 rounded-xl bg-ink/50 px-4 py-3">
        <span>
          <span className="block font-medium">List me in the member directory</span>
          <span className="block text-sm text-muted">Other members can find you by name.</span>
        </span>
        <input
          type="checkbox"
          checked={value.directory_listed}
          onChange={(e) => {
            setSaved(false);
            setValue((v) => ({ ...v, directory_listed: e.target.checked }));
          }}
          className="size-6 shrink-0 accent-gold"
        />
      </label>

      <div className="flex flex-wrap items-center gap-4">
        <button type="submit" className={buttonPrimary}>
          Save privacy settings
        </button>
        <p role="status" className="text-sm text-success">
          {saved ? "Saved (prototype: not stored)." : ""}
        </p>
      </div>
    </form>
  );
}
