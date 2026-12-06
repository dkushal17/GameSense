"use client";

import { useEffect, useState } from "react";

import type { BowlerTypeLine, Venue, VenueHistory } from "@/entities";
import { ApiError, api, type RestClient } from "@/shared/api/rest";
import { cn } from "@/shared/lib/cn";
import { Card, CardHeader } from "@/shared/ui/Card";
import { Skeleton } from "@/shared/ui/Skeleton";
import { StateMessage } from "@/shared/ui/StateMessage";

import { MatchPitchReport } from "./MatchPitchReport";

interface VenueState {
  data: Venue | null;
  missing: boolean;
  error: string | null;
}

/** Loads the venue once: its history ends before the match, so the replay never changes it. */
export function useVenue(matchId: string, client: RestClient = api): VenueState {
  const [state, setState] = useState<VenueState>({ data: null, missing: false, error: null });
  useEffect(() => {
    let current = true;
    client.getVenue(matchId).then(
      (data) => current && setState({ data, missing: false, error: null }),
      (error: unknown) => {
        if (!current) return;
        if (error instanceof ApiError && error.status === 404) setState({ data: null, missing: true, error: null });
        else setState({ data: null, missing: false, error: error instanceof ApiError ? error.message : "Something went wrong." });
      },
    );
    return () => {
      current = false;
    };
  }, [matchId, client]);
  return state;
}

export function VenueOverviewPanel({ matchId, client }: { matchId: string; client?: RestClient }) {
  const { data, missing, error } = useVenue(matchId, client);
  if (missing) return <StateMessage title="No venue data for this match" />;
  if (error) return <StateMessage tone="error" title="Venue unavailable" body={error} />;
  if (!data) return <Skeleton className="h-96 w-full rounded-2xl" />;
  return <VenueOverview venue={data} />;
}

/** A "where this figure comes from" tag: every number on the tab carries one. */
export function DataTag({ kind, children }: { kind: "historical" | "fact"; children: React.ReactNode }) {
  return (
    <span
      data-testid="data-tag"
      data-kind={kind}
      className={cn(
        "inline-flex shrink-0 items-center rounded border border-line px-2 py-1 text-[11px] font-semibold",
        kind === "historical" ? "bg-brand-soft text-brand" : "bg-surface-2 text-muted",
      )}
    >
      {children}
    </span>
  );
}

const DATE = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
export const longDate = (iso: string) => DATE.format(new Date(`${iso}T00:00:00Z`));
const num = (n: number | null, digits = 1) => (n === null ? "—" : n.toFixed(digits));

/** Venue overview (A0, PA.7): the ground and its IPL record before this match. */
export function VenueOverview({ venue }: { venue: Venue }) {
  const h = venue.history;
  return (
    <div className="space-y-6" data-testid="venue-overview">
      <header className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h1 className="font-display text-[28px] leading-8 font-bold" data-testid="venue-name">{venue.name}</h1>
          <p className="mt-1 text-sm text-muted">{venue.city}, {venue.country}</p>
        </div>
      </header>
      <MatchPitchReport report={venue.pitch_report} />
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <Ground venue={venue} />
        {h.matches === 0 ? (
          <StateMessage title="No earlier matches at this ground" body="Historical figures need at least one match played here before this one." />
        ) : <Record h={h} />}
      </div>
      {h.matches > 0 && <PaceSpin h={h} />}
    </div>
  );
}

function Ground({ venue }: { venue: Venue }) {
  const facts: [string, string][] = [];
  if (venue.capacity) facts.push(["Capacity", venue.capacity.toLocaleString("en-IN")]);
  if (venue.opened) facts.push(["Opened", venue.opened]);
  if (venue.ends.length) facts.push(["Ends", venue.ends.join(" · ")]);
  if (venue.surface) facts.push(["Outfield", venue.surface]);
  if (venue.centre_pitches) facts.push(["Pitches", `${venue.centre_pitches} in the centre square`]);
  return (
    <section className="min-w-0 space-y-3" data-testid="venue-ground">
      <h2 className="font-display text-[22px] leading-7 font-bold">Ground specifications</h2>
      {venue.photo && (
        <figure>
          {/* A local file: no external source attribution shown in the UI. */}
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={venue.photo.path}
            alt={`${venue.name}: ${venue.photo.caption.toLowerCase()}`}
            className="aspect-video w-full rounded-xl border border-line object-cover"
          />
        </figure>
      )}
      <dl className="divide-y divide-line border-y border-line">
        {facts.map(([label, value]) => (
          <div key={label} className="grid grid-cols-[5.5rem_1fr] gap-3 py-2 text-sm">
            <dt className="text-muted">{label}</dt>
            <dd className="font-medium">{value}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

function historyLabel(h: VenueHistory): string {
  const seasons = h.first_season === h.last_season ? h.first_season : `${h.first_season}–${h.last_season}`;
  return `Historical · ${h.matches} IPL ${h.matches === 1 ? "match" : "matches"} · ${seasons}`;
}

function Stat({ label, value, sub, testId }: { label: string; value: string; sub?: string; testId: string }) {
  return (
    <div className="min-w-0 border-t border-line pt-2" data-testid={testId}>
      <dt className="text-xs font-semibold text-muted">{label}</dt>
      <dd className="tabular font-display text-[28px] leading-8 font-bold">{value}</dd>
      {sub && <dd className="mt-1 text-xs text-muted">{sub}</dd>}
    </div>
  );
}

function Record({ h }: { h: VenueHistory }) {
  const chase = h.highest_chase;
  const decided = h.batting_first_wins + h.chasing_wins;
  const left: string[] = [];
  if (h.rain_affected) left.push(`${h.rain_affected} rain-affected`);
  if (h.no_result) left.push(`${h.no_result} without a result`);
  return (
    <section className="min-w-0 border-t border-line pt-4 lg:border-t-0 lg:border-l lg:pt-0 lg:pl-6" data-testid="venue-record">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-display text-[22px] leading-7 font-bold">Scoring baseline</h2>
        <DataTag kind="historical">Before {longDate(h.before)}</DataTag>
      </div>
      <div>
        <p className="mt-1 mb-4 text-xs text-muted" data-testid="history-label">
          {historyLabel(h)}
        </p>
        <dl className="grid grid-cols-2 gap-x-4 gap-y-3 xl:grid-cols-4">
          <Stat testId="avg-first" label="Avg 1st innings" value={num(h.first_innings_avg)} />
          <Stat testId="avg-second" label="Avg 2nd innings" value={num(h.second_innings_avg)} />
          <Stat
            testId="avg-powerplay"
            label="Avg powerplay"
            value={num(h.powerplay_avg)}
            sub={h.powerplay_wickets_avg === null ? undefined : `${num(h.powerplay_wickets_avg)} wkts · overs 1–6`}
          />
          <Stat
            testId="highest-chase"
            label="Highest chase"
            value={chase ? `${chase.runs}/${chase.wickets}` : "—"}
            sub={chase ? `${chase.team} v ${chase.opponent}, ${longDate(chase.date)}` : "No successful chase yet"}
          />
        </dl>

        {decided > 0 && (
          <div className="mt-4" data-testid="win-split">
            <p className="mb-2 text-sm font-semibold">Bat first vs chase</p>
            <SplitBar
              a={{ label: "Batting first", value: h.batting_first_wins }}
              b={{ label: "Chasing", value: h.chasing_wins }}
              unit="wins"
            />
          </div>
        )}
        <p className="mt-3 text-[11px] leading-relaxed text-faint" data-testid="history-note">
          Score averages use {h.score_matches} full-length matches
          {left.length > 0 && ` (${left.join(", ")} left out)`}.
          {h.ties > 0 && ` ${h.ties === 1 ? "1 tie" : `${h.ties} ties`} decided by a super over ${h.ties === 1 ? "is" : "are"} not in the win split.`}
          {" "}Super overs are never counted.
        </p>
      </div>
    </section>
  );
}

/** Two-part bar with direct labels: colour is never the only cue. */
function SplitBar({
  a,
  b,
  unit,
}: {
  a: { label: string; value: number };
  b: { label: string; value: number };
  unit: string;
}) {
  const total = a.value + b.value;
  const pa = Math.round((100 * a.value) / total);
  return (
    <div>
      <div className="flex h-3 gap-0.5 overflow-hidden rounded-full" role="img" aria-label={`${a.label} ${a.value} ${unit} (${pa}%), ${b.label} ${b.value} ${unit} (${100 - pa}%)`}>
        {a.value > 0 && <div className="rounded-l-full bg-split-a" style={{ width: `${pa}%` }} />}
        {b.value > 0 && <div className="flex-1 rounded-r-full bg-split-b" />}
      </div>
      <div className="mt-1.5 flex justify-between gap-3 text-xs">
        <span>
          <span className="mr-1.5 inline-block size-2 rounded-full bg-split-a" aria-hidden />
          <span className="font-semibold">{a.label}</span>{" "}
          <span className="tabular whitespace-nowrap text-muted">
            {a.value} · {pa}%
          </span>
        </span>
        <span className="text-right">
          <span className="mr-1.5 inline-block size-2 rounded-full bg-split-b" aria-hidden />
          <span className="font-semibold">{b.label}</span>{" "}
          <span className="tabular whitespace-nowrap text-muted">
            {b.value} · {100 - pa}%
          </span>
        </span>
      </div>
    </div>
  );
}

const TYPE_LABEL: Record<BowlerTypeLine["type"], string> = { pace: "Pace", spin: "Spin", unknown: "Style unknown" };

function PaceSpin({ h }: { h: VenueHistory }) {
  const lines = h.by_type.filter((t) => t.legal_balls > 0);
  const pace = h.by_type.find((t) => t.type === "pace");
  const spin = h.by_type.find((t) => t.type === "spin");
  const rows: [string, (t: BowlerTypeLine) => string][] = [
    ["Overs", (t) => t.overs],
    ["Wickets", (t) => String(t.wickets)],
    ["Economy", (t) => t.economy ?? "—"],
    ["Strike rate", (t) => t.strike_rate ?? "—"],
    ["Dot balls", (t) => (t.dot_pct === null ? "—" : `${t.dot_pct}%`)],
    ["Boundaries", (t) => (t.boundary_pct === null ? "—" : `${t.boundary_pct}% of balls`)],
    ["Bowlers", (t) => String(t.bowlers)],
  ];
  return (
    <Card className="rounded-xl shadow-none" data-testid="pace-spin">
      <CardHeader
        title="Pace vs spin"
        className="[&_h2]:font-display [&_h2]:text-[22px] [&_h2]:leading-7 [&_h2]:font-bold [&_h2]:normal-case [&_h2]:text-text"
        aside={<DataTag kind="historical">{h.matches} matches</DataTag>}
      />
      <div className="px-4 pb-4">
        {pace && spin && pace.wickets + spin.wickets > 0 && (
          <div className="mb-4 max-w-2xl" data-testid="wicket-split">
            <p className="mb-1.5 text-[11px] font-semibold tracking-wide text-muted uppercase">Share of bowlers&apos; wickets</p>
            <SplitBar a={{ label: "Pace", value: pace.wickets }} b={{ label: "Spin", value: spin.wickets }} unit="wkts" />
          </div>
        )}
        <div className="overflow-x-auto">
          <table className="w-full text-sm" data-testid="pace-spin-table">
            <thead>
              <tr className="border-b border-line bg-surface-2 text-left text-[11px] text-muted">
                <th className="py-1.5 font-semibold" scope="col">
                  <span className="sr-only">Measure</span>
                </th>
                {lines.map((t) => (
                  <th key={t.type} scope="col" className="px-2 py-2 text-right font-semibold" data-testid="type-head" data-type={t.type}>
                    {TYPE_LABEL[t.type]}
                    {t.small_sample && <span className="ml-1 font-normal text-extra">(small sample)</span>}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="tabular divide-y divide-line">
              {rows.map(([label, value]) => (
                <tr key={label}>
                  <th scope="row" className="px-2 py-2 text-left font-medium text-muted">
                    {label}
                  </th>
                  {lines.map((t) => (
                    <td key={t.type} className="px-2 py-2 text-right font-semibold" data-testid={`type-${t.type}`}>
                      {value(t)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-3 text-[11px] leading-relaxed text-faint">
          Economy counts wides and no-balls, not byes. Bowling style is known for{" "}
          {h.styles_known_pct === null ? "—" : `${h.styles_known_pct}%`} of balls.
        </p>
      </div>
    </Card>
  );
}
