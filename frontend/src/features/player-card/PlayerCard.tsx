"use client";

import { useEffect, useRef, useState } from "react";

import type { PlayerBatting, PlayerBowling, PlayerCard as Card, PlayerHistory } from "@/entities";
import { ApiError, api, type RestClient } from "@/shared/api/rest";
import { cn } from "@/shared/lib/cn";
import { DERIVED_REFRESH_MS } from "@/shared/lib/config";
import { teamColors } from "@/shared/lib/teamColors";
import { CloseIcon } from "@/shared/ui/icons";
import { Skeleton } from "@/shared/ui/Skeleton";
import { useMatchStore } from "@/stores/matchStore";
import { usePlayerCard } from "@/stores/playerCardStore";

interface CardState {
  data: Card | null;
  error: string | null;
}

/** Loads the open player's card and refreshes it as balls are bowled. */
export function usePlayerCardData(
  matchId: string,
  playerId: string | null,
  client: RestClient = api,
  refreshMs: number = DERIVED_REFRESH_MS,
): CardState {
  const lastSeq = useMatchStore((s) => s.lastSeq);
  const [state, setState] = useState<CardState & { for: string | null }>({ data: null, error: null, for: null });
  const shown = useRef<string | null>(null);

  useEffect(() => {
    if (!playerId) return;
    let current = true;
    // A newly opened player loads at once; live updates for the same player are throttled.
    const delay = shown.current === playerId ? refreshMs : 0;
    const timer = setTimeout(async () => {
      try {
        const data = await client.getPlayerCard(playerId, matchId);
        if (!current) return;
        shown.current = playerId;
        setState({ data, error: null, for: playerId });
      } catch (error) {
        if (!current) return;
        const message = error instanceof ApiError ? error.message : "Something went wrong.";
        setState({ data: null, error: message, for: playerId });
      }
    }, delay);
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [matchId, playerId, lastSeq, client, refreshMs]);

  return state.for === playerId ? state : { data: null, error: null };
}

/** Player Card (B10): a bottom sheet on phones, a side panel from `sm` (ADR 0010). */
export function PlayerCard({ matchId, client }: { matchId: string; client?: RestClient }) {
  const playerId = usePlayerCard((s) => s.playerId);
  const close = usePlayerCard((s) => s.close);
  const finished = useMatchStore((s) => s.detail?.summary.status === "completed");
  const { data, error } = usePlayerCardData(matchId, playerId, client);
  const closeButton = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!playerId) return;
    closeButton.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && close();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [playerId, close]);

  if (!playerId) return null;
  return (
    <div className="fixed inset-0 z-50" data-testid="player-card-layer">
      <div className="absolute inset-0 animate-fade-in bg-black/40" onClick={close} data-testid="player-card-backdrop" />
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="player-card-title"
        className="absolute inset-x-0 bottom-0 flex max-h-[88dvh] animate-sheet-up flex-col rounded-t-xl border border-line bg-surface sm:inset-y-0 sm:right-0 sm:left-auto sm:max-h-none sm:w-[26rem] sm:animate-panel-in sm:rounded-none"
        data-testid="player-card"
      >
        <div className="mx-auto mt-2 h-1 w-10 shrink-0 rounded-full bg-surface-3 sm:hidden" aria-hidden />
        <button
          ref={closeButton}
          type="button"
          onClick={close}
          aria-label="Close player card"
          className="absolute top-3 right-3 inline-flex size-8 items-center justify-center rounded-full text-faint hover:bg-surface-2 hover:text-text"
        >
          <CloseIcon width={16} height={16} />
        </button>
        <div className="overflow-y-auto px-5 pt-4 pb-8">
          {error ? (
            <p className="py-10 text-center text-sm text-wicket" role="alert">
              {error}
            </p>
          ) : data ? (
            <CardBody card={data} finished={finished} />
          ) : (
            <div className="space-y-3 py-2" data-testid="player-card-loading">
              <h2 id="player-card-title" className="sr-only">
                Loading player
              </h2>
              <Skeleton className="h-16 w-full rounded-2xl" />
              <Skeleton className="h-32 w-full rounded-2xl" />
              <Skeleton className="h-40 w-full rounded-2xl" />
            </div>
          )}
        </div>
      </section>
    </div>
  );
}

function CardBody({ card, finished }: { card: Card; finished: boolean }) {
  const colors = teamColors(card.team);
  const hand = card.batting_hand === "left" ? "Left-handed" : card.batting_hand === "right" ? "Right-handed" : null;
  return (
    <div className="space-y-5">
      <header className="flex items-center gap-3 pr-8">
        <span
          className="inline-flex size-14 shrink-0 items-center justify-center rounded-full text-lg font-black text-white"
          style={{ background: `linear-gradient(135deg, ${colors.primary}, ${colors.secondary})` }}
          aria-hidden
          data-testid="player-avatar"
        >
          {initials(card.name)}
        </span>
        <div className="min-w-0">
          <h2 id="player-card-title" className="truncate font-display text-[22px] leading-7 font-bold">
            {card.full_name ?? card.name}
          </h2>
          <p className="truncate text-sm text-muted">
            {card.team.name}
            {card.full_name && card.full_name !== card.name && <span className="text-faint"> · {card.name} on the scorecard</span>}
          </p>
          <p className="mt-1 flex flex-wrap gap-1">
            {card.batting_hand && <Tag>{card.batting_hand === "left" ? "LHB" : "RHB"}</Tag>}
            {card.is_captain && <Tag>Captain</Tag>}
            {card.is_keeper && <Tag>Wicketkeeper</Tag>}
          </p>
        </div>
      </header>

      <dl className="grid grid-cols-3 gap-2 text-center" data-testid="player-facts">
        <Fact label="Role" value={card.role} />
        <Fact label="Bats" value={hand} />
        <Fact label="Bowls" value={card.bowling_style} />
      </dl>

      <section aria-labelledby="this-match">
        <h3 id="this-match" className="mb-2 text-xs font-semibold tracking-wide text-muted uppercase">
          This match
        </h3>
        <div className="divide-y divide-line rounded-2xl border border-line" data-testid="this-match">
          {card.batting.length ? (
            card.batting.map((b) => <BattingLine key={b.innings_no} b={b} />)
          ) : (
            <Empty>{finished ? "Did not bat" : "Has not batted yet"}</Empty>
          )}
          {card.bowling.length ? (
            card.bowling.map((b) => <BowlingLine key={b.innings_no} b={b} />)
          ) : (
            <Empty>{finished ? "Did not bowl" : "Has not bowled yet"}</Empty>
          )}
        </div>
      </section>

      <History history={card.before} />
    </div>
  );
}

function BattingLine({ b }: { b: PlayerBatting }) {
  return (
    <div className="px-3 py-2.5" data-testid="match-batting">
      <p className="flex items-baseline justify-between gap-2">
        <span className="text-sm">
          <span className="text-xl font-black">
            {b.runs}
            {!b.is_out && "*"}
          </span>{" "}
          <span className="text-muted">({b.balls})</span>
        </span>
        <span className="tabular text-xs text-muted">
          {b.fours}×4 · {b.sixes}×6 · SR {b.strike_rate ?? "—"}
        </span>
      </p>
      <p className="text-xs text-muted">{b.dismissal}</p>
    </div>
  );
}

function BowlingLine({ b }: { b: PlayerBowling }) {
  return (
    <div className="flex items-baseline justify-between gap-2 px-3 py-2.5" data-testid="match-bowling">
      <span className="text-sm">
        <span className="text-xl font-black">
          {b.wickets}/{b.runs}
        </span>{" "}
        <span className="text-muted">({b.overs} ov)</span>
      </span>
      <span className="tabular text-xs text-muted">
        {b.maidens} maiden{b.maidens === 1 ? "" : "s"} · Econ {b.economy ?? "—"}
      </span>
    </div>
  );
}

function History({ history }: { history: PlayerHistory }) {
  const { batting, bowling } = history;
  return (
    <section aria-labelledby="before-match">
      <h3 id="before-match" className="text-xs font-semibold tracking-wide text-muted uppercase">
        {history.label} before this match
      </h3>
      <p className="mb-2 text-xs text-faint" data-testid="history-count">
        {history.matches} of the {history.matches_in_data} earlier matches in our data. Not career figures.
      </p>
      {history.matches === 0 ? (
        <Empty boxed>Not in any earlier match in our data</Empty>
      ) : (
        <div className="space-y-3">
          {batting ? (
            <StatGrid
              title="Batting"
              testId="history-batting"
              items={[
                ["Inns", batting.innings],
                ["Runs", batting.runs],
                ["HS", batting.highest],
                ["Avg", batting.average ?? "—"],
                ["SR", batting.strike_rate ?? "—"],
                ["50s/100s", `${batting.fifties}/${batting.hundreds}`],
                ["4s", batting.fours],
                ["6s", batting.sixes],
                ["Not out", batting.not_outs],
              ]}
            />
          ) : (
            <Empty boxed>Did not bat in these matches</Empty>
          )}
          {bowling ? (
            <StatGrid
              title="Bowling"
              testId="history-bowling"
              items={[
                ["Inns", bowling.innings],
                ["Overs", bowling.overs],
                ["Wkts", bowling.wickets],
                ["Econ", bowling.economy ?? "—"],
                ["Avg", bowling.average ?? "—"],
                ["Best", bowling.best ?? "—"],
              ]}
            />
          ) : (
            <Empty boxed>Did not bowl in these matches</Empty>
          )}
        </div>
      )}
    </section>
  );
}

function StatGrid({ title, items, testId }: { title: string; items: [string, string | number][]; testId: string }) {
  return (
    <div className="rounded-2xl border border-line p-3" data-testid={testId}>
      <p className="mb-2 text-sm font-bold">{title}</p>
      <dl className="grid grid-cols-3 gap-x-2 gap-y-3">
        {items.map(([label, value]) => (
          <div key={label}>
            <dt className="text-[11px] text-muted">{label}</dt>
            <dd className="tabular text-base font-bold">{value}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

function Fact({ label, value }: { label: string; value: string | null }) {
  return (
    <div className="flex flex-col justify-center rounded-xl bg-surface-2 px-2 py-2">
      <dt className="text-[11px] text-muted">{label}</dt>
      <dd className={cn("text-sm leading-tight font-semibold break-words", !value && "font-normal text-faint")}>
        {value ?? "Not in data"}
      </dd>
    </div>
  );
}

function Tag({ children }: { children: React.ReactNode }) {
  return <span className="rounded bg-surface-3 px-1.5 py-0.5 text-[10px] font-bold text-muted">{children}</span>;
}

function Empty({ children, boxed = false }: { children: React.ReactNode; boxed?: boolean }) {
  return <p className={cn("px-3 py-2.5 text-sm text-muted", boxed && "rounded-2xl border border-line")}>{children}</p>;
}

export function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "?";
  const first = parts[0][0];
  const last = parts.length > 1 ? parts[parts.length - 1][0] : "";
  return (first + last).toUpperCase();
}
