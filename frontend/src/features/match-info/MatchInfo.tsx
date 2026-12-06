"use client";

import type { MatchDetail, TeamSheet } from "@/entities";
import { cn } from "@/shared/lib/cn";
import { formatStart } from "@/shared/lib/format";
import { Card } from "@/shared/ui/Card";
import { PlayerName } from "@/shared/ui/PlayerName";
import { Skeleton } from "@/shared/ui/Skeleton";
import { TeamMark } from "@/shared/ui/TeamMark";
import { useMatchStore } from "@/stores/matchStore";
import { usePlayerCard } from "@/stores/playerCardStore";
import { useHydrateSettings, useSettings } from "@/stores/settingsStore";

/** Venue, start time, toss, officials, playing XIs and impact players (B11). No result: it would give the replay away. */
export function MatchInfo() {
  const detail = useMatchStore((s) => s.detail);
  const zone = useSettings((s) => s.timeZone);
  useHydrateSettings();
  if (!detail) return <Skeleton className="h-80 w-full rounded-2xl" />;
  return <MatchInfoView detail={detail} timeZone={zone === "auto" ? undefined : zone} />;
}

export function MatchInfoView({
  detail,
  locale,
  timeZone,
}: {
  detail: MatchDetail;
  locale?: string;
  timeZone?: string;
}) {
  const { info, summary } = detail;
  const finished = summary.status === "completed";
  const venueHasCity = info.city && info.venue.toLowerCase().endsWith(info.city.toLowerCase());
  const rows: [string, React.ReactNode][] = [
    ["Series", summary.series_name ?? "—"],
    ["Venue", info.city && !venueHasCity ? `${info.venue}, ${info.city}` : info.venue],
    [
      "Date",
      <span key="date" data-testid="start-time">
        {formatStart(info.start_time, info.start_time_known, locale, info.start_time_known ? timeZone : "UTC")}
        {!info.start_time_known && <span className="ml-1.5 text-xs text-faint">(start time not in data)</span>}
      </span>,
    ],
    ["Toss", info.toss ?? "—"],
    ["Umpires", info.umpires.length ? info.umpires.join(", ") : "—"],
  ];
  return (
    <div className="space-y-6">
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <section aria-labelledby="match-details">
          <h1 id="match-details" className="font-display text-[28px] leading-8 font-bold">Match details</h1>
          <dl className="mt-3 divide-y divide-line border-y border-line">
            {rows.map(([label, value]) => (
              <div key={label} className="grid grid-cols-[5rem_minmax(0,1fr)] gap-3 py-2.5 text-sm sm:grid-cols-[6rem_minmax(0,1fr)]">
                <dt className="text-muted">{label}</dt>
                <dd className="font-medium">{value}</dd>
              </div>
            ))}
          </dl>
        </section>
        <section aria-labelledby="impact-substitutions" className="min-w-0 border-t border-line pt-4 lg:border-t-0 lg:border-l lg:pt-0 lg:pl-6">
          <h2 id="impact-substitutions" className="font-display text-[22px] leading-7 font-bold">Impact substitutions</h2>
          <div className="mt-3 divide-y divide-line border-y border-line">
            {info.teams.map((sheet) => (
              <ImpactPlayer key={sheet.team.id} sheet={sheet} finished={finished} />
            ))}
          </div>
        </section>
      </div>
      <div className="grid items-start gap-4 sm:grid-cols-2 lg:gap-6">
        {info.teams.map((sheet) => (
          <Squad key={sheet.team.id} sheet={sheet} />
        ))}
      </div>
    </div>
  );
}

function Squad({ sheet }: { sheet: TeamSheet }) {
  const impact = sheet.impact_player ?? null;
  return (
    <Card data-testid="squad" className="min-w-0 rounded-xl shadow-none">
      <div className="flex items-center gap-3 px-4 py-3">
        <TeamMark team={sheet.team} size="sm" />
        <div className="min-w-0">
          <h2 className="font-display text-[22px] leading-7 font-bold">{sheet.team.name}</h2>
          <p className="text-xs font-medium text-muted">Playing XI</p>
        </div>
      </div>
      <ol className="divide-y divide-line border-t border-line px-4">
        {sheet.players.map((p, i) => (
          <li key={p.id} className="flex items-center gap-3 py-2 text-sm" data-testid="player">
            <span className="tabular w-5 text-right text-xs text-faint">{i + 1}</span>
            <span className="min-w-0 flex-1">
              <PlayerName
                name={p.name}
                onOpen={() => usePlayerCard.getState().open(p.id)}
                className={cn("font-medium", impact?.replaced_id === p.id && "text-muted")}
              />
            </span>
            {impact?.replaced_id === p.id && <RoleTag label="Subbed out" title={`Replaced by impact player ${impact.player.name}`} />}
            {p.is_captain && <RoleTag label="C" title="Captain" />}
            {p.is_keeper && <RoleTag label="WK" title="Wicketkeeper" />}
          </li>
        ))}
      </ol>
    </Card>
  );
}

function ImpactPlayer({ sheet, finished }: { sheet: TeamSheet; finished: boolean }) {
  const impact = sheet.impact_player;
  return (
    <div className="flex items-start gap-3 py-3">
      <TeamMark team={sheet.team} size="sm" />
      <div className="min-w-0 text-sm">
        <p className="font-semibold">{sheet.team.name}</p>
        <p className="mt-0.5 text-muted" data-testid="impact-player">
          {impact ? (
            <>
              <PlayerName
                name={impact.player.name}
                onOpen={() => usePlayerCard.getState().open(impact.player.id)}
                className="font-semibold text-brand"
              />
              <span className="text-muted">
                {" "}
                in for {impact.replaced} · {ordinal(impact.innings_no)} innings, over {impact.over}
              </span>
            </>
          ) : finished ? "Not used" : "Not used yet"}
        </p>
      </div>
    </div>
  );
}

const ordinal = (n: number) => `${n}${n === 1 ? "st" : n === 2 ? "nd" : n === 3 ? "rd" : "th"}`;

function RoleTag({ label, title }: { label: string; title: string }) {
  return (
    <abbr title={title} className="rounded bg-surface-3 px-1.5 py-0.5 text-[10px] font-bold text-muted no-underline">
      {label}
    </abbr>
  );
}
