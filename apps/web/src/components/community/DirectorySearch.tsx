"use client";

import { useState } from "react";
import type { components } from "@/lib/api/schema";
import { api } from "@/lib/api/client";
import { AvatarImage } from "@/components/ui/AvatarImage";
import { inputClass } from "@/components/ui/layout";

type Entry = components["schemas"]["DirectoryEntry"];

export function DirectorySearch({ initial }: { initial: Entry[] }) {
  const [items, setItems] = useState(initial);
  const [query, setQuery] = useState("");

  async function search(q: string) {
    setQuery(q);
    const trimmed = q.trim();
    if (trimmed.length === 1) return;
    const { data } = await api.GET("/api/v1/directory", { params: { query: { q: trimmed || undefined, limit: 30 } } });
    if (data) setItems(data.items);
  }

  return (
    <>
      <form role="search" className="mb-4" onSubmit={(e) => e.preventDefault()}>
        <label htmlFor="directory-q" className="sr-only">
          Search members
        </label>
        <input id="directory-q" type="search" placeholder="Search by name" value={query} onChange={(e) => void search(e.target.value)} className={inputClass} />
      </form>
      {items.length > 0 ? (
        <ul className="grid gap-3" aria-live="polite">
          {items.map((m) => (
            <li key={m.member_id} className="flex items-center gap-3">
              <span aria-hidden="true" className="grid size-10 shrink-0 place-items-center overflow-hidden rounded-full border-2 border-gold/70 bg-navy text-sm font-bold text-gold-soft">
                <AvatarImage src={m.avatar_url} initials={m.initials} />
              </span>
              <div>
                <p className="font-medium">{m.display_name}</p>
                <p className="text-sm text-muted">
                  {m.level?.display_name ?? ""}
                  {m.country ? ` · ${m.country}` : ""}
                </p>
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-muted">{query ? "No members match that name." : "No members are listed yet."}</p>
      )}
    </>
  );
}
