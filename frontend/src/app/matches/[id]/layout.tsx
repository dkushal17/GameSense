import { PlayerCard } from "@/features/player-card";
import { LiveSession } from "@/features/live-session";
import { ReplayBar } from "@/features/replay-controls";
import { ScoreHeader } from "@/features/score-header";
import { SettingsButton } from "@/features/settings";
import { DewLiveCard } from "@/features/venue";
import { TabNav } from "@/shared/ui/TabNav";

export default async function MatchLayout({
  children,
  params,
}: {
  children: React.ReactNode;
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const base = `/matches/${id}`;
  return (
    <div className="pb-28">
      <LiveSession matchId={id} />
      <ScoreHeader
        actions={<SettingsButton matchId={id} />}
        dewSlot={<DewLiveCard matchId={id} compact />}
        navigation={
          <TabNav
            items={[
              { href: base, label: "Live" },
              { href: `${base}/field`, label: "Field" },
              { href: `${base}/scorecard`, label: "Scorecard" },
              { href: `${base}/charts`, label: "Charts" },
              { href: `${base}/report`, label: "Report" },
              { href: `${base}/venue`, label: "Venue" },
              { href: `${base}/info`, label: "Info" },
            ]}
          />
        }
      />
      <main className="mx-auto mt-4 max-w-7xl px-4 sm:mt-6 sm:px-6">{children}</main>
      <ReplayBar matchId={id} />
      <PlayerCard matchId={id} />
    </div>
  );
}
