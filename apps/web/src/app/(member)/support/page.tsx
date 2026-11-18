import type { Metadata } from "next";
import { Card, PageHeader, buttonPrimary, inputClass, labelClass } from "@/components/ui/layout";

export const metadata: Metadata = { title: "Support" };

const HELP = [
  { q: "Who can see my phone number?", a: "Nobody, unless you choose to share it in Profile → Privacy. You can stop sharing at any time." },
  { q: "How do I report a message?", a: "Use the flag button next to the message in Board Chat. A moderator reviews every report." },
  { q: "How do levels change?", a: "Levels are updated by the RISE 20 team. Every change appears in My Journey." },
];

export default function SupportPage() {
  return (
    <>
      <PageHeader title="Support" intro="Answers to common questions, or send us a message." />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Help centre">
          <div className="grid gap-2">
            {HELP.map((h) => (
              <details key={h.q} className="rounded-xl bg-ink/50 px-4 py-3">
                <summary className="min-h-6 cursor-pointer font-medium">{h.q}</summary>
                <p className="mt-2 text-muted">{h.a}</p>
              </details>
            ))}
          </div>
        </Card>
        <Card title="Contact support">
          <form className="grid gap-4">
            <div>
              <label htmlFor="support-category" className={labelClass}>Topic</label>
              <select id="support-category" className={inputClass} defaultValue="account">
                <option value="account">My account</option>
                <option value="technical">Something isn’t working</option>
                <option value="privacy">Privacy</option>
                <option value="other">Something else</option>
              </select>
            </div>
            <div>
              <label htmlFor="support-subject" className={labelClass}>Subject</label>
              <input id="support-subject" className={inputClass} maxLength={120} />
            </div>
            <div>
              <label htmlFor="support-body" className={labelClass}>Message</label>
              <textarea id="support-body" rows={5} className={`${inputClass} py-3`} maxLength={4000} />
            </div>
            <button type="submit" className={buttonPrimary}>Send</button>
          </form>
        </Card>
      </div>
    </>
  );
}
