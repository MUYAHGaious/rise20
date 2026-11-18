import type { Metadata } from "next";
import { Card, buttonSecondary, hintClass, inputClass, labelClass } from "@/components/ui/layout";
import { Emblem } from "@/components/brand/Emblem";
import { PrivacyForm } from "@/components/profile/PrivacyForm";
import { privacy } from "@/prototype/fixtures";

export const metadata: Metadata = { title: "Profile" };

const SESSIONS = [
  { id: "s1", device: "Chrome on Android", where: "Douala", last: "Active now", current: true },
  { id: "s2", device: "Edge on Windows", where: "Yaoundé", last: "2 days ago", current: false },
];

export default function ProfilePage() {
  return (
    <>
      <h1 className="sr-only">Profile</h1>
      <section aria-label="Your account" className="gold-card mb-5 flex items-center gap-4 rounded-[1.75rem] p-5 sm:p-6">
        <span aria-hidden="true" className="grid size-16 shrink-0 place-items-center rounded-full bg-white/10 font-display text-xl font-bold text-gold ring-2 ring-gold">
          PM
        </span>
        <div className="min-w-0 flex-1">
          <p className="truncate font-display text-2xl font-bold tracking-tight">Prisca Manga</p>
          <p className="truncate text-white/75">@prisca_manga, GENESIS level</p>
        </div>
        <Emblem name="genesis" size={56} className="hidden sm:block" />
      </section>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Personal details">
          <form className="grid gap-4">
            <div>
              <label htmlFor="display-name" className={labelClass}>Display name</label>
              <input id="display-name" className={inputClass} defaultValue="Prisca Manga" maxLength={60} autoComplete="name" />
            </div>
            <div>
              <label htmlFor="username" className={labelClass}>Username</label>
              <input id="username" className={`${inputClass} text-muted`} defaultValue="prisca_manga" readOnly aria-describedby="username-hint" />
              <p id="username-hint" className={hintClass}>Usernames can’t be changed.</p>
            </div>
            <div>
              <label htmlFor="phone" className={labelClass}>Phone (optional)</label>
              <input id="phone" type="tel" inputMode="tel" autoComplete="tel" className={inputClass} placeholder="+237 6XX XX XX XX" />
            </div>
            <div>
              <label htmlFor="whatsapp" className={labelClass}>WhatsApp (optional)</label>
              <input id="whatsapp" type="tel" inputMode="tel" className={inputClass} defaultValue="+237 690 00 01 09" />
            </div>
            <button type="submit" className={buttonSecondary}>Save details</button>
          </form>
        </Card>

        <Card title="Privacy and contact sharing">
          <PrivacyForm initial={privacy} />
        </Card>

        <Card title="Signed-in devices">
          <ul className="divide-y divide-line">
            {SESSIONS.map((s) => (
              <li key={s.id} className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0">
                <div>
                  <p className="font-medium">
                    {s.device} {s.current ? <span className="text-sm text-success">· this device</span> : null}
                  </p>
                  <p className="text-sm text-muted">{s.where} · {s.last}</p>
                </div>
                {s.current ? null : (
                  <button type="button" className="min-h-11 rounded-lg px-3 text-sm font-semibold text-declined-text hover:bg-ink">
                    Sign out
                  </button>
                )}
              </li>
            ))}
          </ul>
          <button type="button" className={`${buttonSecondary} mt-3 w-full`}>Sign out all other devices</button>
        </Card>

        <Card title="Account">
          <div className="grid gap-3">
            <button type="button" className={buttonSecondary}>Change password</button>
            <button type="button" className="min-h-12 rounded-xl px-5 font-semibold text-declined-text hover:bg-ink">
              Request account closure
            </button>
          </div>
        </Card>
      </div>
    </>
  );
}
