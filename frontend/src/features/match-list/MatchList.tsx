"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import type { MatchDetail, MatchSummary, ReplayStatus } from "@/entities";
import { ApiError, api } from "@/shared/api/rest";
import { formatStart } from "@/shared/lib/format";
import { BackIcon } from "@/shared/ui/icons";
import { Skeleton } from "@/shared/ui/Skeleton";
import { StateMessage } from "@/shared/ui/StateMessage";
import { StatusBadge } from "@/shared/ui/StatusBadge";
import { TeamMark } from "@/shared/ui/TeamMark";
import { WinChance } from "@/shared/ui/WinChance";

const POLL_MS = 4000;
const GROUPS: { title: string; statuses: MatchSummary["status"][] }[] = [
  { title: "Live", statuses: ["live", "innings_break"] },
  { title: "Upcoming", statuses: ["upcoming"] },
  { title: "Recent", statuses: ["completed"] },
];

export function MatchList() {
  const [matches, setMatches] = useState<MatchSummary[] | null>(null);
  const [preview, setPreview] = useState<{ detail: MatchDetail; replay?: ReplayStatus } | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    let loading = false;
    const load = async () => {
      if (loading) return;
      loading = true;
      try {
        const list = await api.getMatches();
        if (!active) return;
        setMatches(list);
        setError(null);
        if (list.length !== 1) {
          setPreview(null);
          return;
        }
        const id = list[0].id;
        const [detail, replay] = await Promise.allSettled([api.getMatch(id), api.getReplay(id)]);
        if (active) {
          setPreview(detail.status === "fulfilled"
            ? { detail: detail.value, replay: replay.status === "fulfilled" ? replay.value : undefined }
            : null);
        }
      } catch (e) {
        if (active) setError(e instanceof ApiError ? e.message : "Could not load matches.");
      } finally {
        loading = false;
      }
    };
    void load();
    const timer = setInterval(load, POLL_MS);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, []);

  if (error && !matches) {
    return (
      <StateMessage
        tone="error"
        title="Match server not reachable"
        body={
          <>
            {error}
            <br />
            Start it with <code className="rounded bg-surface-3 px-1.5 py-0.5">./tasks.ps1 serve</code> in{" "}
            <code className="rounded bg-surface-3 px-1.5 py-0.5">backend/</code>.
          </>
        }
      />
    );
  }
  if (!matches) {
    return (
      <div className="space-y-3" aria-busy="true" aria-label="Loading matches">
        <Skeleton className="h-5 w-24" />
        <Skeleton className="h-52 w-full rounded-xl" />
      </div>
    );
  }
  if (matches.length === 0) {
    return <StateMessage title="No matches yet" body="Load a match file to get started." />;
  }

  return (
    <div className="space-y-8">
      {GROUPS.map(({ title, statuses }) => {
        const group = matches.filter((m) => statuses.includes(m.status));
        if (group.length === 0) return null;
        return (
          <section key={title} aria-labelledby={`group-${title}`}>
            <h2 id={`group-${title}`} className="mb-3 text-[13px] font-semibold tracking-wide text-muted uppercase">
              {title}
            </h2>
            <div className="space-y-3">
              {group.map((match) => {
                const context = preview?.detail.summary.id === match.id && preview.detail.summary.status === match.status
                  ? preview
                  : null;
                return <MatchCard key={match.id} match={context?.detail.summary ?? match} detail={context?.detail} replay={context?.replay} />;
              })}
            </div>
          </section>
        );
      })}
    </div>
  );
}

export function MatchCard({ match, detail, replay }: { match: MatchSummary; detail?: MatchDetail; replay?: ReplayStatus }) {
  const scoreFor = (teamId: string) => match.scores.find((s) => s.team_id === teamId);
  const series = match.series_name === "Indian Premier League, Final"
    ? `IPL ${match.start_date.slice(0, 4)} Final`
    : match.series_name ?? "Match";
  const header = detail?.header;
  const insights = detail?.insights;

  return (
    <Link
      href={`/matches/${match.id}`}
      className="group block rounded-xl border border-line bg-surface p-4 transition-colors hover:border-brand sm:p-6 focus-visible:ring-2 focus-visible:ring-brand focus-visible:outline-none"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-3">
        <div className="min-w-0">
          <p className="text-base font-semibold">{series}</p>
          <p className="mt-0.5 text-xs text-muted">
            {match.venue} · {formatStart(`${match.start_date}T12:00:00Z`, false, "en-GB", "UTC")}
          </p>
        </div>
        <StatusBadge status={match.status} replay />
      </div>
      <div className="grid gap-4 pt-4 md:grid-cols-2 md:gap-6">
        <div className="flex flex-col justify-between gap-3">
          {[match.home, match.away].map((team) => {
            const score = scoreFor(team.id);
            const batting = header?.batting_team.id === team.id;
            return (
              <div key={team.id} className="grid grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-2.5 sm:gap-3">
                <TeamMark team={team} />
                <div className="min-w-0">
                  <p className="text-sm leading-5 font-semibold sm:text-base">{team.name}</p>
                  {score && <p className="text-xs text-muted">
                    {batting && header.target !== null
                      ? `Chasing ${header.target} · CRR ${header.current_run_rate}`
                      : `${score.innings_no === 1 ? "1st" : "2nd"} innings${batting ? ` · RR ${header.current_run_rate}` : ""}`}
                  </p>}
                </div>
                {score ? (
                  <div className="tabular shrink-0 text-right">
                    <span className="font-display text-[26px] leading-7 font-bold">{score.runs}/{score.wickets}</span>
                    <span className="block text-xs text-muted sm:ml-1.5 sm:inline">({score.overs} ov)</span>
                  </div>
                ) : (
                  <span className="text-right text-xs text-muted">Yet to bat</span>
                )}
              </div>
            );
          })}
        </div>
        <div className="flex min-w-0 flex-col justify-between gap-3 border-t border-line pt-3 md:border-t-0 md:border-l md:pt-0 md:pl-6">
          <div className="space-y-2">
            {replay && (
              <p className="tabular text-xs font-semibold text-brand">
                {replay.state === "finished" ? "Replay complete" : `Ball ${replay.position} / ${replay.total}`}
              </p>
            )}
            <p className="tabular text-sm font-semibold">
              {match.status_text}
              {match.status === "live" && header?.required_run_rate && (
                <span className="font-normal text-muted"> · RRR {header.required_run_rate}</span>
              )}
            </p>
            {insights && <WinChance
              win={insights.win}
              label={insights.pressure ? `Formula estimate · PI ${insights.pressure.pi} ${insights.pressure.band}` : undefined}
            />}
          </div>
          <div className="flex items-center justify-between gap-2 border-t border-line pt-2 text-sm font-semibold text-brand">
            <span>{match.status === "live" ? "Open live match" : "Open match replay"}</span>
            <BackIcon width={17} height={17} className="rotate-180 transition-transform group-hover:translate-x-0.5" />
          </div>
        </div>
      </div>
    </Link>
  );
}
