import type { Metadata } from "next";
import { Card, PageHeader } from "@/components/ui/layout";
import { JourneyProgress } from "@/components/journey/JourneyProgress";
import { LottiePlayer } from "@/components/ui/LottiePlayer";
import { journey } from "@/prototype/fixtures";

export const metadata: Metadata = { title: "My Journey" };

export default function JourneyPage() {
  const current = journey.levels.find((l) => l.state === "current");
  return (
    <>
      <PageHeader title="My Journey" intro="The five community levels and where you are now." />
      <div className="grid gap-4">
        <Card title="Levels">
          <LottiePlayer name="trophy" className="mx-auto mb-2 h-40 w-full max-w-sm" />
          <JourneyProgress journey={journey} />
          <p className="mt-4">
            You are at <span className="font-semibold text-accent">{current?.display_name}</span>. Level changes are
            made by the RISE 20 team and appear in your history below.
          </p>
        </Card>
        <Card title="History">
          <ol className="grid gap-3">
            {journey.history.map((h) => (
              <li key={h.changed_at} className="flex justify-between gap-4">
                <span>Joined {h.level.display_name}</span>
                <time dateTime={h.changed_at} className="text-muted">
                  {new Intl.DateTimeFormat("en-GB", { dateStyle: "medium" }).format(new Date(h.changed_at))}
                </time>
              </li>
            ))}
          </ol>
        </Card>
      </div>
    </>
  );
}
