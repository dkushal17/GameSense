"use client";

import Link from "next/link";
import { useMemo, useState } from "react";

import type { Ball, OverEnd } from "@/entities";
import { cn } from "@/shared/lib/cn";
import { BallChip } from "@/shared/ui/BallChip";
import { Card } from "@/shared/ui/Card";
import { PlayerName } from "@/shared/ui/PlayerName";
import { Skeleton } from "@/shared/ui/Skeleton";
import { StateMessage } from "@/shared/ui/StateMessage";
import { useMatchStore } from "@/stores/matchStore";
import { usePlayerCard } from "@/stores/playerCardStore";

import { buildFeedRows, type FeedFilter } from "./rows";

const FILTERS: { id: FeedFilter; label: string }[] = [
  { id: "all", label: "All balls" },
  { id: "boundaries", label: "Boundaries" },
  { id: "wickets", label: "Wickets" },
];

/** Ball-by-ball commentary, newest first (B3). */
export function BallFeed({ latestSlot }: { latestSlot?: React.ReactNode }) {
  const balls = useMatchStore((s) => s.balls);
  const latestSeq = useMatchStore((s) => s.latest?.seq);
  const loaded = useMatchStore((s) => s.detail !== null);
  return <BallFeedView balls={balls} latestSeq={latestSeq} loaded={loaded} latestSlot={latestSlot} />;
}

export function BallFeedView({
  balls,
  latestSeq,
  loaded = true,
  latestSlot,
}: {
  balls: Ball[];
  latestSeq?: number;
  loaded?: boolean;
  latestSlot?: React.ReactNode;
}) {
  const [filter, setFilter] = useState<FeedFilter>("all");
  const rows = useMemo(() => buildFeedRows(balls, filter), [balls, filter]);

  if (!loaded) {
    return (
      <div className="space-y-2" aria-busy="true">
        {Array.from({ length: 5 }, (_, i) => (
          <Skeleton key={i} className="h-14 w-full rounded-xl" />
        ))}
      </div>
    );
  }
  if (balls.length === 0) {
    return <StateMessage title="No balls bowled yet" body="Commentary appears here, newest first, as the replay runs." />;
  }

  return (
    <section aria-label="Ball by ball commentary">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h1 className="font-display text-[22px] leading-7 font-bold">Ball-by-ball timeline</h1>
        <div className="flex gap-1.5" role="group" aria-label="Filter commentary">
          {FILTERS.map((f) => (
            <button
              key={f.id}
              type="button"
              aria-pressed={filter === f.id}
              onClick={() => setFilter(f.id)}
              className={cn(
                "rounded-full border px-3 py-1.5 text-xs font-semibold transition",
                filter === f.id
                  ? "border-brand bg-brand-soft text-brand"
                  : "border-line bg-surface text-muted hover:text-text",
              )}
            >
              {f.label}
            </button>
          ))}
        </div>
      </div>

      <Card className="overflow-hidden rounded-xl shadow-none">
        <ol className="divide-y divide-line" data-testid="feed">
          {rows.map((row) => {
            if (row.kind === "innings") {
              return (
                <li key={row.key} className="bg-surface-2 px-4 py-2 text-[11px] font-bold tracking-wider text-muted uppercase" data-testid="innings-row">
                  {row.inningsNo === 1 ? "1st" : "2nd"} innings
                </li>
              );
            }
            if (row.kind === "over") return <OverRow key={row.key} over={row.over} />;
            return <BallRow key={row.key} ball={row.ball} fresh={row.ball.seq === latestSeq} latestSlot={latestSlot} />;
          })}
        </ol>
        {filter !== "all" && !rows.some((row) => row.kind === "ball") && (
          <p className="px-4 py-5 text-sm text-muted">{filter === "wickets" ? "No wickets yet" : "No boundaries yet"}</p>
        )}
      </Card>
    </section>
  );
}

function BallRow({ ball, fresh, latestSlot }: { ball: Ball; fresh: boolean; latestSlot?: React.ReactNode }) {
  const highlight = ball.is_wicket ? "wicket" : ball.is_six ? "six" : ball.is_four ? "four" : null;
  return (
    <li
      data-testid="ball-row"
      data-highlight={highlight ?? undefined}
      className={cn(
        "relative px-3 py-3 sm:px-4",
        fresh && "animate-slide-in",
        highlight === "wicket" && "bg-wicket/8",
        highlight === "six" && "bg-six/8",
        highlight === "four" && "bg-four/8",
      )}
    >
      {highlight && (
        <span
          aria-hidden
          className={cn(
            "absolute inset-y-0 left-0 w-1",
            highlight === "wicket" && "bg-wicket",
            highlight === "six" && "bg-six",
            highlight === "four" && "bg-four",
          )}
        />
      )}
      <div className="flex gap-2.5 sm:gap-3">
        <div className="flex shrink-0 flex-col items-center gap-1 sm:flex-row sm:items-start sm:gap-3">
          <span className="tabular pt-0.5 text-xs font-mono font-medium text-muted sm:w-9">{ball.label}</span>
          <BallChip chip={ball.chip} animate={fresh} />
        </div>
        <div className="min-w-0 flex-1">
          {highlight && (
            <span
              className={cn(
                "mb-1 inline-block rounded px-1.5 py-0.5 text-[10px] font-bold tracking-wide uppercase",
                highlight === "wicket" && "bg-wicket/12 text-wicket",
                highlight === "six" && "bg-six/12 text-six",
                highlight === "four" && "bg-four/12 text-brand",
              )}
              data-testid="badge"
            >
              {highlight === "wicket" ? "Wicket" : highlight}
            </span>
          )}
          <p className={cn("text-sm leading-snug", highlight && "font-medium")}>{ball.text}</p>
          <p className="mt-1 flex min-w-0 flex-wrap items-baseline gap-x-1 text-xs text-muted" data-testid="ball-players">
            <PlayerName name={ball.bowler} onOpen={() => usePlayerCard.getState().open(ball.bowler_id)} className="font-semibold" />
            <span className="shrink-0">to</span>
            <PlayerName name={ball.batter} onOpen={() => usePlayerCard.getState().open(ball.batter_id)} className="font-semibold" />
          </p>
        </div>
        <div className="flex shrink-0 flex-col items-end gap-1 self-start pt-0.5">
          <span className="tabular text-xs font-semibold text-muted">{ball.score}</span>
          {ball.placed && <FieldLink seq={ball.seq} />}
        </div>
      </div>
      {fresh && latestSlot && <div className="mt-2.5">{latestSlot}</div>}
    </li>
  );
}

/** Opens this ball on the Field View (B7). */
function FieldLink({ seq }: { seq: number }) {
  const matchId = useMatchStore((s) => s.matchId);
  if (!matchId) return null;
  return (
    <Link
      href={`/matches/${matchId}/field?ball=${seq}`}
      className="rounded border border-line bg-surface px-2 py-1 text-[11px] font-semibold text-brand hover:border-brand"
      data-testid="field-link"
    >
      Field
    </Link>
  );
}

function OverRow({ over }: { over: OverEnd }) {
  return (
    <li data-testid="over-row" className="bg-brand-soft px-3 py-2.5 sm:px-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p className="text-sm font-bold">
          End of over {over.over}
          <span className="ml-2 font-semibold text-muted">
            {over.runs} run{over.runs === 1 ? "" : "s"}
            {over.wickets > 0 && ` · ${over.wickets} wkt${over.wickets === 1 ? "" : "s"}`}
          </span>
        </p>
        <p className="tabular text-sm font-black">{over.score}</p>
      </div>
      <p className="mt-1 text-xs text-muted">
        {over.batters}
        {over.bowler && <span className="block sm:ml-3 sm:inline">{over.bowler}</span>}
      </p>
    </li>
  );
}
