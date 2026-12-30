import type { Metadata } from "next";
import { JourneyProgress } from "@/components/journey/JourneyProgress";
import { Card, PageHeader } from "@/components/ui/layout";
import { LottiePlayer } from "@/components/ui/LottiePlayer";
import { requireMember } from "@/lib/api/server";

export const metadata: Metadata = { title: "My Journey" };

export default async function JourneyPage() {
  const { api } = await requireMember();
  const { data: journey } = await api.GET("/api/v1/journey");
  if (!journey) throw new Error("Journey unavailable");
  const current = journey.levels.find((l) => l.state === "current");
  return (
    <>
      <PageHeader title="My Journey" intro="The five community levels and where you are now." />
      <div className="grid gap-4">
        <Card title="Levels">
          <LottiePlayer name="trophy" className="mx-auto mb-2 h-40 w-full max-w-sm" />
          <JourneyProgress journey={journey} />
          <p className="mt-4">
            {current ? (
              <>
                You are at <span className="font-semibold text-accent">{current.display_name}</span>.{" "}
              </>
            ) : null}
            Level advances happen automatically as you receive 4 confirmed gifts as a Legend and join the next board. Every change appears in your history below.
          </p>
        </Card>
        <Card title="History">
          {journey.history.length > 0 ? (
            <ol className="grid gap-3">
              {journey.history.map((h) => (
                <li key={`${h.level.code}-${h.changed_at}`} className="flex flex-wrap justify-between gap-x-4 gap-y-1">
                  <span>
                    Reached {h.level.display_name}
                    {h.reason ? <span className="text-muted"> · {h.reason}</span> : null}
                  </span>
                  <time dateTime={h.changed_at} className="text-muted">
                    {new Intl.DateTimeFormat("en-GB", { dateStyle: "medium" }).format(new Date(h.changed_at))}
                  </time>
                </li>
              ))}
            </ol>
          ) : (
            <p className="text-muted">No level changes yet.</p>
          )}
        </Card>
      </div>
    </>
  );
}
