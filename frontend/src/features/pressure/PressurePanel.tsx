"use client";

import { useEffect, useRef, useState } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceArea,
  ReferenceDot,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { InningsPressure, Pressure, PressureBand, PressurePoint, Team } from "@/entities";
import { ApiError, api, type RestClient } from "@/shared/api/rest";
import { DERIVED_REFRESH_MS } from "@/shared/lib/config";
import { cn } from "@/shared/lib/cn";
import { bandColor, pressureForTeam } from "@/shared/lib/pressure";
import { Card, CardHeader } from "@/shared/ui/Card";
import { InningsSwitch } from "@/shared/ui/InningsSwitch";
import { PressureTeamToggle } from "@/shared/ui/PressureTeamToggle";
import { Skeleton } from "@/shared/ui/Skeleton";
import { StateMessage } from "@/shared/ui/StateMessage";
import { useMatchStore } from "@/stores/matchStore";

interface PressureState {
  data: Pressure | null;
  error: string | null;
}

/** Loads the Pressure Index and refreshes it (throttled) as balls arrive. */
export function usePressure(matchId: string, client: RestClient = api, refreshMs: number = DERIVED_REFRESH_MS): PressureState {
  const lastSeq = useMatchStore((s) => s.lastSeq);
  const [state, setState] = useState<PressureState>({ data: null, error: null });
  const loaded = useRef(false);

  useEffect(() => {
    let current = true;
    const timer = setTimeout(
      async () => {
        try {
          const data = await client.getPressure(matchId);
          if (!current) return;
          loaded.current = true;
          setState({ data, error: null });
        } catch (error) {
          if (!current) return;
          setState((s) => ({ ...s, error: error instanceof ApiError ? error.message : "Something went wrong." }));
        }
      },
      loaded.current ? refreshMs : 0,
    );
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [matchId, lastSeq, client, refreshMs]);

  return state;
}

/** Pressure Index (B8, P5.5): now, what drives it, and the innings so far. */
export function PressurePanel({ matchId, client }: { matchId: string; client?: RestClient }) {
  const { data, error } = usePressure(matchId, client);
  if (error && !data) return <StateMessage tone="error" title="Pressure Index unavailable" body={error} />;
  if (!data) return <Skeleton className="h-80 w-full rounded-2xl" />;
  return <PressurePanelView pressure={data} />;
}

export function PressurePanelView({ pressure }: { pressure: Pressure }) {
  const withBalls = pressure.innings.filter((i) => i.points.length > 0);
  const [picked, setPicked] = useState<number | null>(null);
  const [showPeak, setShowPeak] = useState(false);
  const summary = useMatchStore((s) => s.detail?.summary);
  const pressureTeamId = useMatchStore((s) => s.pressureTeamId);
  const setPressureTeam = useMatchStore((s) => s.setPressureTeam);
  if (withBalls.length === 0) {
    return (
      <StateMessage title="No Pressure Index yet" body="It starts after the first legal ball." />
    );
  }
  const innings = withBalls.find((i) => i.innings_no === picked) ?? withBalls[withBalls.length - 1];
  const teams: readonly [Team, Team] | null = summary
    ? [summary.home, summary.away]
    : withBalls.length >= 2
      ? [withBalls[0].team, withBalls[1].team]
      : null;
  const activeTeam = teams?.find((t) => t.id === pressureTeamId) ?? innings.team;
  const isBowling = activeTeam.id !== innings.team.id;
  const displayPoints = isBowling
    ? innings.points.map((p) => {
        const flipped = pressureForTeam(p.pi, p.band, pressure.bands, innings.team.id, activeTeam.id);
        return {
          ...p,
          pi: flipped.value,
          band: flipped.band,
          d: 1 - p.d,
          b: 1 - p.b,
          r: 1 - p.r,
          w: 1 - p.w,
          reason: null,
        };
      })
    : innings.points;
  const latest = displayPoints[displayPoints.length - 1];
  const peak = displayPoints.reduce((max, point) => (point.pi > max.pi ? point : max));
  const highShare = Math.round(
    (100 * displayPoints.filter((p) => p.band === "High" || p.band === "Extreme").length) /
      displayPoints.length,
  );
  const displayInnings: InningsPressure = isBowling
    ? { ...innings, points: displayPoints, latest_reason: null }
    : innings;
  return (
    <Card className="rounded-xl shadow-none" data-testid="pressure-panel">
      <CardHeader
        title="Pressure breakdown"
        className="[&_h2]:font-display [&_h2]:text-[22px] [&_h2]:leading-7 [&_h2]:font-bold [&_h2]:normal-case [&_h2]:text-text"
        aside={
          <div className="flex flex-wrap items-center justify-end gap-2">
            {teams && (
              <PressureTeamToggle
                teams={teams}
                active={activeTeam}
                onToggle={(id) => setPressureTeam(id)}
              />
            )}
            <span className="rounded border border-line bg-surface-2 px-2 py-1 text-xs text-muted">
              {pressure.profile} profile
            </span>
          </div>
        }
      />
      <div className="grid items-start gap-4 px-4 pb-4 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:gap-6">
        <div className="min-w-0 space-y-4">
          {withBalls.length > 1 && (
            <InningsSwitch
              options={withBalls.map((i) => {
                const last = i.points[i.points.length - 1];
                const score = pressureForTeam(last.pi, last.band, pressure.bands, i.team.id, pressureTeamId);
                return {
                  innings_no: i.innings_no,
                  label: `${i.team.short_name} batting`,
                  score: `PI ${score.value}`,
                };
              })}
              value={innings.innings_no}
              onChange={setPicked}
            />
          )}
          <div className="flex items-center gap-1" role="group" aria-label="Pressure reading">
            {[{ label: "Latest", peak: false }, { label: "Peak", peak: true }].map((choice) => (
              <button
                key={choice.label}
                type="button"
                onClick={() => setShowPeak(choice.peak)}
                aria-pressed={showPeak === choice.peak}
                className={cn(
                  "rounded border px-2.5 py-1 text-xs font-semibold focus-visible:outline-2 focus-visible:outline-brand",
                  showPeak === choice.peak ? "border-brand bg-brand-soft text-brand" : "border-line text-muted",
                )}
              >
                {choice.label}
              </button>
            ))}
          </div>
          <Now
            point={showPeak ? peak : latest}
            bands={pressure.bands}
            reason={showPeak ? peak.reason : displayInnings.latest_reason}
            teamLabel={teams ? activeTeam.short_name : undefined}
          />
          <Components point={showPeak ? peak : latest} isBowling={isBowling} />
        </div>
        <div className="min-w-0 border-t border-line pt-3 lg:border-t-0 lg:border-l lg:pt-0 lg:pl-6">
          <h3 className="font-display text-[22px] leading-7 font-bold">Pressure history (0–100)</h3>
          <PressureChart innings={displayInnings} bands={pressure.bands} peak={peak} highlightPeak={showPeak} />
          <p className="mt-2 border-l-2 border-brand pl-2 text-xs text-muted">
            Peak {peak.pi} ({peak.band}) after {peak.overs} overs · {highShare}% of legal balls in High or Extreme
          </p>
        </div>
      </div>
    </Card>
  );
}

function Now({
  point,
  bands,
  reason,
  teamLabel,
}: {
  point: PressurePoint;
  bands: PressureBand[];
  reason: string | null;
  teamLabel?: string;
}) {
  const color = bandColor(bands, point.band);
  return (
    <div className="flex items-center gap-3" data-testid="pressure-now">
      <span className="tabular font-display text-[40px] leading-none font-bold">{point.pi}</span>
      <div className="min-w-0">
        <p className="flex items-center gap-1.5 text-sm font-bold">
          <span className="size-2.5 rounded-full" style={{ background: color }} aria-hidden />
          {point.band}
          {teamLabel && <span className="font-semibold text-muted">· on {teamLabel}</span>}
          <span className="font-normal text-faint">· after {point.overs} overs</span>
        </p>
        {reason && <p className="text-xs text-muted">{withoutBand(reason)}</p>}
      </div>
    </div>
  );
}

/** "Pressure High: 3 dots in a row." -> "3 dots in a row." (the band is shown beside it). */
export function withoutBand(reason: string): string {
  const cut = reason.replace(/^Pressure [A-Za-z]+:\s*/, "");
  return cut.charAt(0).toUpperCase() + cut.slice(1);
}

/** The four parts of the index, each 0–100% of its cap (config/pressure_v2.yaml). */
export function componentRows(
  p: PressurePoint,
  isBowling = false,
): { key: string; label: string; value: number; fact: string }[] {
  const pct = (v: number) => Math.round(v * 100);
  const chase = p.required_run_rate !== null;
  const rate =
    chase
      ? `needs ${p.required_run_rate!.toFixed(2)}, going at ${p.run_rate.toFixed(2)}`
      : p.par_run_rate !== null
        ? `${p.run_rate.toFixed(2)} vs par ${p.par_run_rate.toFixed(2)}`
        : `run rate ${p.run_rate.toFixed(2)}`;
  if (isBowling) {
    return [
      { key: "d", label: "Scoring flow", value: pct(p.d), fact: `${p.dot_streak} dots in a row` },
      { key: "b", label: "Boundaries conceded", value: pct(p.b), fact: `${p.balls_since_boundary} balls since a four or six` },
      { key: "r", label: chase ? "Rate vs required" : "Rate vs par", value: pct(p.r), fact: rate },
      { key: "w", label: "Wicket drought", value: pct(p.w), fact: `${p.recent_wickets} in the recent window` },
    ];
  }
  return [
    { key: "d", label: "Dot balls", value: pct(p.d), fact: `${p.dot_streak} in a row` },
    { key: "b", label: "Boundary drought", value: pct(p.b), fact: `${p.balls_since_boundary} balls since a four or six` },
    { key: "r", label: chase ? "Required rate" : "Run rate vs par", value: pct(p.r), fact: rate },
    { key: "w", label: "Recent wickets", value: pct(p.w), fact: `${p.recent_wickets} in the recent window` },
  ];
}

function Components({ point, isBowling = false }: { point: PressurePoint; isBowling?: boolean }) {
  return (
    <ul className="space-y-2.5" aria-label="What drives the Pressure Index" data-testid="pressure-components">
      {componentRows(point, isBowling).map((c) => (
        <li key={c.key} data-testid="pressure-component" data-key={c.key}>
          <p className="flex items-baseline justify-between gap-2 text-sm">
            <span className="font-semibold">{c.label}</span>
            <span className="tabular text-xs text-muted">
              {c.fact} · <span className="font-bold text-text">{c.value}%</span>
            </span>
          </p>
          <div
            className="mt-1 h-2 overflow-hidden rounded-full bg-surface-3"
            role="meter"
            aria-label={c.label}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={c.value}
          >
            <div className="h-full rounded-full bg-brand" style={{ width: `${c.value}%` }} />
          </div>
        </li>
      ))}
    </ul>
  );
}

interface Row {
  over: number;
  pi: number;
  band: string;
  overs: string;
  wicket: boolean;
  reason: string | null;
}

export function pressureRows(innings: InningsPressure): Row[] {
  return innings.points.map((p) => ({
    over: Math.round((p.legal_ball / 6) * 100) / 100,
    pi: p.pi,
    band: p.band,
    overs: p.overs,
    wicket: p.wicket,
    reason: p.reason,
  }));
}

const axis = { stroke: "var(--faint)", fontSize: 11, tickLine: false, axisLine: false } as const;

function PressureChart({ innings, bands, peak, highlightPeak }: { innings: InningsPressure; bands: PressureBand[]; peak: PressurePoint; highlightPeak: boolean }) {
  const rows = pressureRows(innings);
  const wickets = rows.filter((r) => r.wicket).length;
  return (
    <div data-testid="pressure-chart" data-points={rows.length} data-wickets={wickets}>
      <p className="mb-1 flex items-center justify-between text-xs text-muted">
        <span>{innings.team.short_name} innings, after every legal ball</span>
        <span className="flex items-center gap-1">
          <span className="font-black text-wicket" aria-hidden>
            ✕
          </span>
          wicket
        </span>
      </p>
      <div className="h-56 sm:h-68">
        <ResponsiveContainer>
          <LineChart data={rows} margin={{ top: 8, right: 8, left: -22, bottom: 0 }}>
            {bands.map((b, i) => (
              <ReferenceArea
                key={b.name}
                y1={b.min}
                y2={i === bands.length - 1 ? 100 : bands[i + 1].min}
                fill={bandColor(bands, b.name)}
                fillOpacity={0.08}
                stroke="none"
                ifOverflow="hidden"
                label={{ value: b.name, position: "insideRight", fontSize: 10, fill: "var(--faint)" }}
              />
            ))}
            <CartesianGrid vertical={false} stroke="var(--line)" strokeOpacity={0.6} />
            <XAxis dataKey="over" type="number" domain={[0, "dataMax"]} allowDecimals={false} {...axis} />
            <YAxis domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} {...axis} />
            <Tooltip content={<Tip />} cursor={{ stroke: "var(--faint)", strokeDasharray: "3 3" }} />
            {highlightPeak && <ReferenceDot x={Math.round((peak.legal_ball / 6) * 100) / 100} y={peak.pi} r={5} fill={bandColor(bands, peak.band)} stroke="var(--surface)" strokeWidth={2} />}
            <Line
              type="linear"
              dataKey="pi"
              name="Pressure Index"
              stroke="var(--brand)"
              strokeWidth={2}
              dot={<WicketDot />}
              activeDot={{ r: 4 }}
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

function WicketDot(props: { cx?: number; cy?: number; payload?: Row; index?: number }) {
  const { cx, cy, payload } = props;
  if (!payload?.wicket || cx === undefined || cy === undefined) return <g key={props.index} />;
  const s = 4.5;
  return (
    <g key={props.index} data-testid="pressure-wicket">
      <circle cx={cx} cy={cy} r={7} fill="var(--surface)" />
      <path d={`M${cx - s} ${cy - s}L${cx + s} ${cy + s}M${cx + s} ${cy - s}L${cx - s} ${cy + s}`} stroke="var(--wicket)" strokeWidth={2.2} strokeLinecap="round" />
    </g>
  );
}

function Tip({ active, payload }: { active?: boolean; payload?: { payload: Row }[] }) {
  if (!active || !payload?.length) return null;
  const r = payload[0].payload;
  return (
    <div className="max-w-56 rounded-xl border border-line bg-surface p-2 text-xs shadow-card">
      <p className="font-bold">
        {r.overs} ov · PI {r.pi} <span className="font-normal text-muted">({r.band})</span>
      </p>
      {r.wicket && <p className="font-semibold text-wicket">Wicket</p>}
      {r.reason && <p className="text-muted">{r.reason}</p>}
    </div>
  );
}
