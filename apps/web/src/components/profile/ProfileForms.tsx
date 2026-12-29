"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import type { components } from "@/lib/api/schema";
import { api, errorMessage, fieldErrors } from "@/lib/api/client";
import { PasswordInput } from "@/components/ui/PasswordInput";
import { buttonPrimary, buttonSecondary, formatWhen, hintClass, inputClass, labelClass } from "@/components/ui/layout";

type S = components["schemas"];

function Status({ state }: { state: { ok: boolean; text: string } | null }) {
  if (!state) return null;
  return (
    <p role="status" className={`text-sm font-medium ${state.ok ? "text-success" : "text-declined-text"}`}>
      {state.text}
    </p>
  );
}

/** Lets a member opt into automatic next-board joining as soon as 4 Sparks gift them. */
export function AutoJoinForm({ me }: { me: S["Me"] }) {
  const router = useRouter();
  const [enabled, setEnabled] = useState(me.auto_join_next_board ?? false);
  const [busy, setBusy] = useState(false);
  const [state, setState] = useState<{ ok: boolean; text: string } | null>(null);

  async function toggle(checked: boolean) {
    setBusy(true);
    setState(null);
    const { data, error } = await api.PATCH("/api/v1/me", {
      body: { auto_join_next_board: checked },
    });
    setBusy(false);
    if (error) {
      setState({ ok: false, text: errorMessage(error) });
      return;
    }
    setEnabled(data?.auto_join_next_board ?? checked);
    setState({
      ok: true,
      text: checked
        ? "Auto-join enabled. We’ll move you up automatically after 4 gifts."
        : "Auto-join turned off. You’ll get a 24-hour countdown popup instead.",
    });
    router.refresh();
  }

  return (
    <div className="grid gap-3">
      <label className="flex min-h-11 cursor-pointer items-center justify-between gap-4">
        <span>
          <span className="block font-medium">Auto-join next board automatically</span>
          <span className="block text-sm text-muted">
            As soon as 4 Sparks gift you on your board, RISE 20 automatically joins the next level
            for you and starts your 24-hour gift countdown — protecting your account from the
            24-hour system takeover.
          </span>
        </span>
        <input
          type="checkbox"
          checked={enabled}
          disabled={busy}
          onChange={(e) => void toggle(e.target.checked)}
          className="size-5 shrink-0 accent-gold"
        />
      </label>
      <Status state={state} />
    </div>
  );
}

export function DetailsForm({ me }: { me: S["Me"] }) {
  const router = useRouter();
  const [state, setState] = useState<{ ok: boolean; text: string } | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  return (
    <form
      className="grid gap-4"
      onSubmit={async (e) => {
        e.preventDefault();
        const data = new FormData(e.currentTarget);
        const whatsapp = String(data.get("whatsapp") ?? "").trim();
        const { error } = await api.PATCH("/api/v1/me", {
          body: {
            display_name: String(data.get("display_name") ?? "").trim(),
            phone: String(data.get("phone") ?? "").trim(),
            whatsapp: whatsapp || null,
          },
        });
        setErrors(error ? fieldErrors(error) : {});
        setState(error ? { ok: false, text: errorMessage(error) } : { ok: true, text: "Saved." });
        if (!error) router.refresh();
      }}
    >
      <div>
        <label htmlFor="display-name" className={labelClass}>
          Display name
        </label>
        <input id="display-name" name="display_name" className={inputClass} defaultValue={me.display_name} maxLength={60} autoComplete="name" aria-invalid={errors.display_name ? true : undefined} />
        {errors.display_name ? <p className="mt-1.5 text-sm text-declined-text">{errors.display_name}</p> : null}
      </div>
      <div>
        <label htmlFor="username" className={labelClass}>
          Username
        </label>
        <input id="username" className={`${inputClass} text-muted`} defaultValue={me.username} readOnly aria-describedby="username-hint" />
        <p id="username-hint" className={hintClass}>
          Usernames can’t be changed.
        </p>
      </div>
      <div>
        <label htmlFor="email" className={labelClass}>
          Email
        </label>
        <input id="email" className={`${inputClass} text-muted`} defaultValue={me.email} readOnly />
      </div>
      <div>
        <label htmlFor="phone" className={labelClass}>
          Phone
        </label>
        <input id="phone" name="phone" type="tel" inputMode="tel" autoComplete="tel" className={inputClass} defaultValue={me.phone ?? ""} aria-invalid={errors.phone ? true : undefined} />
        <p className={errors.phone ? "mt-1.5 text-sm text-declined-text" : hintClass}>{errors.phone ?? "Required. One account per phone number."}</p>
      </div>
      <div>
        <label htmlFor="whatsapp" className={labelClass}>
          WhatsApp (optional)
        </label>
        <input id="whatsapp" name="whatsapp" type="tel" inputMode="tel" className={inputClass} defaultValue={me.whatsapp ?? ""} aria-invalid={errors.whatsapp ? true : undefined} />
        {errors.whatsapp ? <p className="mt-1.5 text-sm text-declined-text">{errors.whatsapp}</p> : null}
      </div>
      <div className="flex flex-wrap items-center gap-4">
        <button type="submit" className={buttonSecondary}>
          Save details
        </button>
        <Status state={state} />
      </div>
    </form>
  );
}

const OPTIONS: { value: S["PrivacySettings"]["phone"]; label: string }[] = [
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

/** Consent-based contact sharing (PRD §7.2, §19). Every choice is recorded and can be changed back. */
export function PrivacyForm({ initial }: { initial: S["PrivacySettings"] }) {
  const [value, setValue] = useState(initial);
  const [state, setState] = useState<{ ok: boolean; text: string } | null>(null);
  return (
    <form
      onSubmit={async (e) => {
        e.preventDefault();
        const { data, error } = await api.PATCH("/api/v1/me/privacy", { body: value });
        if (data) setValue(data);
        setState(error ? { ok: false, text: errorMessage(error) } : { ok: true, text: "Saved. Your choices apply straight away." });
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
                    checked ? "bg-navy text-white" : "text-muted hover:text-fg"
                  }`}
                >
                  <input
                    id={id}
                    type="radio"
                    name={f.key}
                    value={o.value}
                    checked={checked}
                    onChange={() => {
                      setState(null);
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
      <label className="flex min-h-11 cursor-pointer items-center justify-between gap-4 border-b border-line py-3">
        <span>
          <span className="block font-medium">List me in the member directory</span>
          <span className="block text-sm text-muted">Other members can find you by name.</span>
        </span>
        <input
          type="checkbox"
          checked={value.directory_listed}
          onChange={(e) => {
            setState(null);
            setValue((v) => ({ ...v, directory_listed: e.target.checked }));
          }}
          className="size-6 shrink-0 accent-gold"
        />
      </label>
      <div className="flex flex-wrap items-center gap-4">
        <button type="submit" className={buttonPrimary}>
          Save privacy settings
        </button>
        <Status state={state} />
      </div>
    </form>
  );
}

export function Sessions({ items }: { items: S["SessionItem"][] }) {
  const router = useRouter();
  return (
    <>
      <ul className="divide-y divide-line">
        {items.map((s) => (
          <li key={s.id} className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0">
            <div>
              <p className="font-medium">
                {s.device ?? "Unknown device"} {s.current ? <span className="text-sm text-success">· this device</span> : null}
              </p>
              <p className="text-sm text-muted">
                {s.approximate_location ? `${s.approximate_location} · ` : ""}last active {formatWhen(s.last_seen_at)}
              </p>
            </div>
            {s.current ? null : (
              <button
                type="button"
                onClick={async () => {
                  await api.DELETE("/api/v1/auth/sessions/{session_id}", { params: { path: { session_id: s.id } } });
                  router.refresh();
                }}
                className="min-h-11 rounded-full px-4 text-sm font-semibold text-declined-text hover:bg-ink"
              >
                Sign out
              </button>
            )}
          </li>
        ))}
      </ul>
      {items.length > 1 ? (
        <button
          type="button"
          onClick={async () => {
            await api.POST("/api/v1/auth/sessions/revoke-others");
            router.refresh();
          }}
          className={`${buttonSecondary} mt-3 w-full`}
        >
          Sign out all other devices
        </button>
      ) : null}
    </>
  );
}

const PREF_LABEL: Record<string, string> = {
  "security.new_sign_in": "Sign-ins from a new device",
  "account.status": "Changes to your account status",
  "review.decided": "Review decisions",
  "group.assigned": "Board position changes",
  "level.updated": "Level changes",
  "moderation.outcome": "Moderation outcomes",
  announcement: "Announcements",
  "chat.digest": "Daily summary of unread chat",
};

export function EmailPreferences({ initial }: { initial: S["NotificationPreference"][] }) {
  const [items, setItems] = useState(initial);
  return (
    <ul className="grid gap-2">
      {items.map((p) => (
        <li key={p.event_type}>
          <label className="flex min-h-11 items-center justify-between gap-4 border-b border-line py-2">
            <span>
              {PREF_LABEL[p.event_type] ?? p.event_type}
              {p.can_disable ? null : <span className="block text-xs text-muted">Always sent, for your security</span>}
            </span>
            <input
              type="checkbox"
              checked={p.email_enabled}
              disabled={!p.can_disable}
              onChange={async (e) => {
                const { data } = await api.PATCH("/api/v1/me/notification-preferences", {
                  body: { items: [{ event_type: p.event_type, email_enabled: e.target.checked }] },
                });
                if (data) setItems(data.items);
              }}
              className="size-6 shrink-0 accent-gold"
            />
          </label>
        </li>
      ))}
    </ul>
  );
}

export function ChangePassword() {
  const [open, setOpen] = useState(false);
  const [state, setState] = useState<{ ok: boolean; text: string } | null>(null);
  if (!open) {
    return (
      <button type="button" onClick={() => setOpen(true)} className={buttonSecondary}>
        Change password
      </button>
    );
  }
  return (
    <form
      className="grid gap-3"
      onSubmit={async (e) => {
        e.preventDefault();
        const data = new FormData(e.currentTarget);
        const { error } = await api.POST("/api/v1/auth/change-password", {
          body: { current_password: String(data.get("current") ?? ""), new_password: String(data.get("new") ?? "") },
        });
        const fields = error ? fieldErrors(error) : {};
        setState(error ? { ok: false, text: fields.new_password ?? fields.current_password ?? errorMessage(error) } : { ok: true, text: "Password changed. Your other devices were signed out." });
        if (!error) e.currentTarget.reset();
      }}
    >
      <label htmlFor="pw-current" className={labelClass}>
        Current password
      </label>
      <PasswordInput id="pw-current" name="current" autoComplete="current-password" required />
      <label htmlFor="pw-new" className={labelClass}>
        New password
      </label>
      <PasswordInput id="pw-new" name="new" autoComplete="new-password" required minLength={12} />
      <p className={hintClass}>At least 12 characters.</p>
      <button type="submit" className={buttonPrimary}>
        Save new password
      </button>
      <Status state={state} />
    </form>
  );
}

export function Blocks({ items }: { items: S["MemberRef"][] }) {
  const router = useRouter();
  if (items.length === 0) return <p className="text-muted">You haven’t blocked anyone.</p>;
  return (
    <ul className="grid gap-2">
      {items.map((m) => (
        <li key={m.member_id} className="flex items-center justify-between gap-3 border-b border-line py-2">
          <span>{m.display_name}</span>
          <button
            type="button"
            onClick={async () => {
              await api.DELETE("/api/v1/blocks/{member_id}", { params: { path: { member_id: m.member_id } } });
              router.refresh();
            }}
            className="min-h-11 rounded-full px-4 text-sm font-semibold text-accent hover:bg-surface"
          >
            Unblock
          </button>
        </li>
      ))}
    </ul>
  );
}

export function CloseAccount() {
  const [open, setOpen] = useState(false);
  const [state, setState] = useState<{ ok: boolean; text: string } | null>(null);
  if (!open) {
    return (
      <button type="button" onClick={() => setOpen(true)} className="min-h-12 rounded-full px-5 font-semibold text-declined-text hover:bg-ink">
        Request account closure
      </button>
    );
  }
  return (
    <form
      className="grid gap-3"
      onSubmit={async (e) => {
        e.preventDefault();
        const reason = String(new FormData(e.currentTarget).get("reason") ?? "").trim();
        const { error } = await api.POST("/api/v1/me/closure-request", { body: { reason: reason || null } });
        setState(error ? { ok: false, text: errorMessage(error) } : { ok: true, text: "Request sent. The team will confirm by email." });
      }}
    >
      <p className="text-muted">The team removes your contact details and personal information, frees your board position and signs you out everywhere. Your chat messages remain, shown as “Former member”.</p>
      <label htmlFor="closure-reason" className={labelClass}>
        Reason (optional)
      </label>
      <textarea id="closure-reason" name="reason" rows={2} maxLength={1000} className={`${inputClass} py-3`} />
      <button type="submit" className="min-h-12 justify-self-start rounded-full bg-declined px-5 font-semibold text-white">
        Send closure request
      </button>
      <Status state={state} />
    </form>
  );
}
