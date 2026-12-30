import type { Metadata } from "next";
import { DirectorySearch } from "@/components/community/DirectorySearch";
import { LottiePlayer } from "@/components/ui/LottiePlayer";
import { Card, PageHeader, formatWhen } from "@/components/ui/layout";
import { requireMember } from "@/lib/api/server";

export const metadata: Metadata = { title: "Community" };

export default async function CommunityPage() {
  const { api } = await requireMember();
  const [{ data: announcements }, { data: directory }] = await Promise.all([
    api.GET("/api/v1/announcements", { params: { query: { limit: 20 } } }),
    api.GET("/api/v1/directory", { params: { query: { limit: 30 } } }),
  ]);
  return (
    <>
      <PageHeader
        title="Community"
        intro="Announcements from the RISE 20 team and members who chose to be listed."
        action={<LottiePlayer name="say-hi" loop className="h-16 w-24 shrink-0 sm:h-24 sm:w-32" />}
      />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Announcements">
          {announcements && announcements.items.length > 0 ? (
            <ul className="grid gap-5">
              {announcements.items.map((a) => (
                <li key={a.id}>
                  <h3 className="font-semibold">{a.title}</h3>
                  <p className="whitespace-pre-line text-muted">{a.body}</p>
                  <p className="mt-1 text-sm text-muted">{formatWhen(a.published_at)}</p>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-muted">No announcements yet.</p>
          )}
        </Card>
        <Card title="Member directory">
          <DirectorySearch initial={directory?.items ?? []} />
          <p className="mt-4 text-sm text-muted">Only members who turned on “List me in the directory” in Profile appear here.</p>
        </Card>
      </div>
    </>
  );
}
