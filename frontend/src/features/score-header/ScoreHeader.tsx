"use client";

import Link from "next/link";

import type { LiveHeader, LiveInsights, MatchDetail, Team } from "@/entities";
import { cn } from "@/shared/lib/cn";
import { plural } from "@/shared/lib/format";
import { pressureForTeam } from "@/shared/lib/pressure";
import { teamGradient } from "@/shared/lib/teamColors";
import { BallChip } from "@/shared/ui/BallChip";
import { Card } from "@/shared/ui/Card";
import { BackIcon, BallIcon, BatIcon } from "@/shared/ui/icons";
import { PlayerName } from "@/shared/ui/PlayerName";
import { PressureMeter } from "@/shared/ui/PressureMeter";
import { PressureTeamToggle } from "@/shared/ui/PressureTeamToggle";
import { Skeleton } from "@/shared/ui/Skeleton";
import { StatusBadge } from "@/shared/ui/StatusBadge";
import { TeamMark } from "@/shared/ui/TeamMark";
import { WinChance } from "@/shared/ui/WinChance";
import { useMatchStore } from "@/stores/matchStore";
import { usePlayerCard } from "@/stores/playerCardStore";

/** Live score strip with crease stats and dew summary above tab navigation (B2). `actions` sit by the status. */
export function ScoreHeader({
  actions,
  dewSlot,
  navigation,
}: {
  actions?: React.ReactNode;
  dewSlot?: React.ReactNode;
  navigation?: React.ReactNode;
}) {
  const detail = useMatchStore((s) => s.detail);
  const latestSeq = useMatchStore((s) => s.latest?.seq ?? 0);

  if (!detail) {
    return (
      <div className="mx-auto max-w-7xl space-y-3 px-4 pt-3 sm:px-6" aria-busy="true" aria-label="Loading match">
        <Skeleton className="h-28 w-full rounded-xl" />
        {navigation}
      </div>
    );
  }

  return (
    <>
      <ScoreStrip detail={detail} pulseKey={latestSeq} actions={actions} dewSlot={dewSlot} navigation={navigation} />
      {!detail.header && <div className="mx-auto mt-4 max-w-7xl px-4 sm:px-6"><PreMatchCard detail={detail} /></div>}
    </>
  );
}

export function ScoreStrip({
  detail,
  pulseKey = 0,
  actions,
  dewSlot,
  navigation,
}: {
  detail: MatchDetail;
  pulseKey?: number;
  actions?: React.ReactNode;
  dewSlot?: React.ReactNode;
  navigation?: React.ReactNode;
}) {
  const { summary, header } = detail;
  return (
    <section aria-label="Match scoreboard" className="relative z-30 border-b border-line bg-surface">
      {header && (
        <div className="h-0.5" style={{ background: teamGradient(header.batting_team) }} data-testid="team-accent" />
      )}
      <div className="mx-auto max-w-7xl px-4 pt-2 sm:px-6">
        <div className="mb-1.5 flex items-center gap-1.5 sm:gap-2">
          <Link
            href="/"
            aria-label="Back to matches"
            className="-ml-1 inline-flex size-8 shrink-0 items-center justify-center rounded-lg text-muted hover:bg-surface-2 hover:text-text"
          >
            <BackIcon width={18} height={18} />
          </Link>
          <p className="min-w-0 flex-1 truncate text-xs font-medium text-muted">
            {summary.series_name} · {summary.venue}
          </p>
          <StatusBadge status={summary.status} replay />
          {actions}
        </div>

        <div className="grid gap-3 pb-2.5 md:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)] md:gap-6">
          <div className="min-w-0 space-y-2.5">
            <div>
              {header ? (
                <ScoreLine header={header} pulseKey={pulseKey} />
              ) : (
                <div className="flex items-center gap-2.5">
                  <TeamMark team={summary.home} />
                  <span className="text-xs font-bold text-muted">vs</span>
                  <TeamMark team={summary.away} />
                  <p className="text-sm font-semibold">
                    {summary.home.name} <span className="text-muted">vs</span> {summary.away.name}
                  </p>
                </div>
              )}
              <p
                className={cn("mt-1.5 text-xs font-semibold sm:text-sm", summary.status === "completed" ? "text-brand" : "text-text")}
                data-testid="status-text"
              >
                {summary.status_text}
              </p>
            </div>
            {header && <CreaseCard header={header} showChase={false} />}
          </div>
          {(detail.insights || dewSlot) && (
            <div className="min-w-0 space-y-2.5 md:border-l md:border-line md:pl-6">
              {detail.insights && <InsightStrip insights={detail.insights} battingTeamId={header?.batting_team.id} />}
              {dewSlot}
            </div>
          )}
        </div>
        {navigation}
      </div>
    </section>
  );
}

/** Win chance bar in team colours and the Pressure Index meter, on every tab (B8, B12). */
export function InsightStrip({ insights, battingTeamId }: { insights: LiveInsights; battingTeamId?: string }) {
  const { win, pressure } = insights;
  const pressureTeamId = useMatchStore((s) => s.pressureTeamId);
  const setPressureTeam = useMatchStore((s) => s.setPressureTeam);
  const teams: readonly [Team, Team] = [win.first_team, win.second_team];
  const battingId = battingTeamId ?? (pressure?.innings_no === 1 ? win.first_team.id : win.second_team.id);
  const activeTeam = teams.find((t) => t.id === pressureTeamId) ?? teams.find((t) => t.id === battingId) ?? teams[0];
  const shown = pressure ? pressureForTeam(pressure.pi, pressure.band, insights.pressure_bands, battingId, activeTeam.id) : null;
  const reason = shown?.isBowling ? `Bowling pressure on ${activeTeam.short_name} (batting side at ${100 - shown.value})` : insights.pressure_reason;

  return (
    <div className="flex items-center gap-3 sm:gap-4" data-testid="insight-strip">
      <div className="min-w-0 flex-1">
        <WinChance win={win} label="Win chance" />
        <p className="mt-0.5 text-[10px] leading-3 text-muted">Formula estimate</p>
      </div>
      {shown && (
        <div className="flex shrink-0 items-center gap-1.5">
          <div className="flex flex-col items-center">
            <PressureMeter value={shown.value} band={shown.band} bands={insights.pressure_bands} reason={reason} />
            <PressureTeamToggle teams={teams} active={activeTeam} onToggle={setPressureTeam} />
          </div>
          {reason && (
            <details className="group self-start">
              <summary aria-label="Why pressure changed" className="grid size-6 cursor-pointer list-none place-items-center rounded-full border border-line text-xs font-semibold text-muted hover:text-brand focus-visible:outline-2 focus-visible:outline-brand [&::-webkit-details-marker]:hidden">
                ?
              </summary>
              <p className="absolute right-4 z-10 mt-1 w-60 max-w-[calc(100vw-2rem)] rounded-lg border border-line bg-surface p-3 text-xs text-text shadow-card sm:right-6">
                {reason}
              </p>
            </details>
          )}
        </div>
      )}
    </div>
  );
}

export function ScoreLine({ header, pulseKey = 0 }: { header: LiveHeader; pulseKey?: number }) {
  const chasing = header.target !== null;
  return (
    <div className="flex items-center justify-between gap-3 sm:gap-5">
      <div className="flex min-w-0 items-center gap-3">
        <TeamMark team={header.batting_team} size="lg" />
        <div className="min-w-0">
          <p className="text-xs leading-tight font-semibold text-muted">{header.batting_team.name}</p>
          <p className="tabular flex items-baseline gap-2 leading-none">
            <span key={pulseKey} className="animate-pop-in font-display text-[32px] leading-none font-bold tracking-tight sm:text-[40px]" data-testid="score">
              {header.runs}/{header.wickets}
            </span>
            <span className="text-base font-semibold text-muted" data-testid="overs">
              ({header.overs})
            </span>
          </p>
          {header.first_innings && (
            <p className="mt-1 text-xs text-muted" data-testid="first-innings">
              {header.bowling_team.short_name} {header.first_innings.runs}/{header.first_innings.wickets} (
              {header.first_innings.overs})
            </p>
          )}
        </div>
      </div>
      <dl className="tabular grid shrink-0 grid-cols-[auto_auto] gap-x-3 gap-y-0.5 text-right text-xs">
        <dt className="text-muted">CRR</dt>
        <dd className="font-bold" data-testid="crr">
          {header.current_run_rate}
        </dd>
        {chasing && (
          <>
            <dt className="text-muted">Target</dt>
            <dd className="font-bold" data-testid="target">
              {header.target}
            </dd>
            <dt className="text-muted">RRR</dt>
            <dd className="font-bold text-brand-2" data-testid="rrr">
              {header.required_run_rate ?? "-"}
            </dd>
          </>
        )}
      </dl>
    </div>
  );
}

export function CreasePanel() {
  const detail = useMatchStore((s) => s.detail);
  if (!detail) return <Skeleton className="h-48 w-full rounded-xl" />;
  if (!detail.header) return null;
  const { insights } = detail;
  return (
    <div className="space-y-4">
      <CreaseCard header={detail.header} showChase={false} />
      {insights?.pressure_reason && (
        <aside aria-label="Latest pressure change" className="border-l-2 border-brand py-1 pl-3">
          <p className="text-sm font-semibold">Latest pressure change</p>
          <p className="mt-1 text-xs text-muted">{insights.pressure_reason}</p>
        </aside>
      )}
    </div>
  );
}

export function CreaseCard({ header, showChase = true }: { header: LiveHeader; showChase?: boolean }) {
  const chasing = header.target !== null && header.runs_needed !== null && header.balls_left !== null;
  return (
    <section aria-label="At the crease" className="overflow-hidden rounded-xl border border-line bg-surface">
      {showChase && chasing && (
        <div className="flex items-center justify-between gap-2 bg-brand-2/10 px-4 py-2.5 text-sm" data-testid="chase">
          <span className="font-semibold">
            Need <span className="tabular font-black">{plural(header.runs_needed ?? 0, "run")}</span> from{" "}
            <span className="tabular font-black">{plural(header.balls_left ?? 0, "ball")}</span>
          </span>
          <span className="tabular text-xs text-muted">RRR {header.required_run_rate ?? "-"}</span>
        </div>
      )}

      <div className="divide-y divide-line">
        <div className="px-3 py-3 sm:px-4">
          <h2 className="mb-2 text-sm font-semibold">At the crease</h2>
          <div className="mb-1 grid grid-cols-[minmax(0,1fr)_repeat(4,1.9rem)] text-[11px] font-semibold text-muted sm:grid-cols-[minmax(0,1fr)_repeat(4,2.3rem)]">
            <span>Batter</span>
            <span className="text-right">R</span>
            <span className="text-right">B</span>
            <span className="text-right">4s</span>
            <span className="text-right">6s</span>
          </div>
          {header.batters.length === 0 && <p className="py-1 text-sm text-muted">New batters coming in…</p>}
          {header.batters.map((b) => (
            <div
              key={b.id}
              className="tabular grid grid-cols-[minmax(0,1fr)_repeat(4,1.9rem)] items-center py-1 text-sm sm:grid-cols-[minmax(0,1fr)_repeat(4,2.3rem)]"
              data-testid="batter"
            >
              <span className={cn("flex min-w-0 items-center gap-1.5", b.on_strike ? "font-bold" : "text-muted")}>
                {b.on_strike ? (
                  <BatIcon width={14} height={14} className="shrink-0 text-brand" aria-label="on strike" />
                ) : (
                  <span className="w-3.5 shrink-0" />
                )}
                <PlayerName name={b.name} onOpen={() => usePlayerCard.getState().open(b.id)}>
                  {b.name}
                  {b.on_strike && "*"}
                </PlayerName>
              </span>
              <span className="text-right font-bold">{b.runs}</span>
              <span className="text-right text-muted">{b.balls}</span>
              <span className="text-right text-muted">{b.fours}</span>
              <span className="text-right text-muted">{b.sixes}</span>
            </div>
          ))}
        </div>

        {header.bowler && (
          <div className="flex flex-wrap items-center justify-between gap-x-2 gap-y-1 px-3 py-3 text-sm sm:px-4">
            <span className="flex min-w-0 items-center gap-1.5 font-semibold">
              <BallIcon width={14} height={14} className="shrink-0 text-wicket" />
              <PlayerName name={header.bowler.name} onOpen={() => usePlayerCard.getState().open(header.bowler!.id)} />
            </span>
            <span className="tabular shrink-0 text-muted" data-testid="bowler-figures">
              <span className="font-bold text-text">
                {header.bowler.overs}-{header.bowler.maidens}-{header.bowler.runs}-{header.bowler.wickets}
              </span>{" "}
              · Econ {header.bowler.economy}
            </span>
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-3 sm:px-4">
          <div className="flex min-w-0 items-center gap-2">
            <span className="shrink-0 text-[11px] font-semibold tracking-wide text-faint uppercase">This over</span>
            <ol className="flex flex-wrap gap-1.5" aria-label="This over" data-testid="this-over">
              {header.this_over.map((chip, i) => (
                <li key={`${i}-${chip}`}>
                  <BallChip chip={chip} size="sm" animate={i === header.this_over.length - 1} />
                </li>
              ))}
            </ol>
          </div>
          {header.partnership && (
            <span className="tabular text-xs text-muted" data-testid="partnership">
              Partnership <span className="font-bold text-text">{header.partnership.runs}</span> (
              {header.partnership.balls})
            </span>
          )}
        </div>
      </div>
    </section>
  );
}

function PreMatchCard({ detail }: { detail: MatchDetail }) {
  return (
    <Card className="px-5 py-6 text-center">
      <p className="font-semibold">The match hasn&apos;t started yet</p>
      <p className="mt-1 text-sm text-muted">{detail.info.toss ?? "Waiting for the toss"}</p>
      <p className="mt-4 text-sm text-muted">
        Press <span className="font-semibold text-brand">Play</span> or{" "}
        <span className="font-semibold text-brand">Next ball</span> below to start the live replay.
      </p>
    </Card>
  );
}
