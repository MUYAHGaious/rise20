import type { Metadata } from "next";
import { Card, PageHeader, inputClass } from "@/components/ui/layout";

export const metadata: Metadata = { title: "Community" };

const ANNOUNCEMENTS = [
  { id: "a1", title: "Community guidelines updated", body: "We clarified how reports are handled and how long chat history is kept.", date: "16 Nov" },
  { id: "a2", title: "Thursday community call", body: "Join the monthly call at 18:00 (Douala time) to meet other boards.", date: "10 Nov" },
];

const DIRECTORY = [
  { name: "Esther Mbah", initials: "EM", level: "GENESIS", country: "Cameroon" },
  { name: "Mireille Ebode", initials: "ME", level: "GENESIS", country: "Gabon" },
  { name: "Paul Ekane", initials: "PE", level: "IGNITE", country: null },
];

export default function CommunityPage() {
  return (
    <>
      <PageHeader title="Community" intro="Announcements from the RISE 20 team and members who chose to be listed." />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Announcements">
          <ul className="grid gap-4">
            {ANNOUNCEMENTS.map((a) => (
              <li key={a.id}>
                <h3 className="font-semibold">{a.title}</h3>
                <p className="text-muted">{a.body}</p>
                <p className="mt-1 text-sm text-muted">{a.date}</p>
              </li>
            ))}
          </ul>
        </Card>
        <Card title="Member directory">
          <form role="search" className="mb-4">
            <label htmlFor="directory-q" className="sr-only">Search members</label>
            <input id="directory-q" type="search" placeholder="Search by name" className={inputClass} />
          </form>
          <ul className="grid gap-3">
            {DIRECTORY.map((m) => (
              <li key={m.name} className="flex items-center gap-3">
                <span aria-hidden="true" className="grid size-10 place-items-center rounded-full border-2 border-gold/70 bg-navy text-sm font-bold text-gold-soft">
                  {m.initials}
                </span>
                <div>
                  <p className="font-medium">{m.name}</p>
                  <p className="text-sm text-muted">
                    {m.level}
                    {m.country ? ` · ${m.country}` : ""}
                  </p>
                </div>
              </li>
            ))}
          </ul>
          <p className="mt-4 text-sm text-muted">Only members who turned on “List me in the directory” appear here.</p>
        </Card>
      </div>
    </>
  );
}
