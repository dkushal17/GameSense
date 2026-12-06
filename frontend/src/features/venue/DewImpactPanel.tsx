"use client";

import { useEffect, useRef, useState } from "react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type {
  DewFactor,
  DewImpact,
  DewInningsSummary,
  DewPointInTime,
} from "@/entities";
import { ApiError, api, type RestClient } from "@/shared/api/rest";
import { cn } from "@/shared/lib/cn";
import { Card, CardHeader } from "@/shared/ui/Card";
import { Skeleton } from "@/shared/ui/Skeleton";
import { StateMessage } from "@/shared/ui/StateMessage";
import { useMatchStore } from "@/stores/matchStore";

import { DewScenarioGuide } from "./DewLiveCard";

interface DewState {
  data: DewImpact | null;
  missing: boolean;
  error: string | null;
}

export const BAND_COLOR: Record<string, string> = {
  Low: "var(--band-0)",
  Moderate: "var(--band-1)",
  High: "var(--band-3)",
  Unavailable: "var(--muted)",
};

const BAND_HELP: Record<string, string> = {
  Low: "Large temperature–dew point gap or active breeze keeps surface moisture likelihood low.",
  Moderate: "Conditions sit near the heuristic threshold; watch for early evening dampness or towel use.",
  High: "Narrow temperature–dew point spread with calm nighttime cooling signals high condensation potential.",
  Unavailable: "Required historical weather values are missing or invalid for this timestamp.",
};

export function formatIstTime(iso: string, timeZone = "Asia/Kolkata"): string {
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return iso;
  return new Intl.DateTimeFormat("en-GB", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
    timeZone,
  }).format(dt);
}

/** Loads replay-synchronized dew-risk data whenever replay ``lastSeq`` or ``inspectSeq`` changes. */
export function useDewImpact(
  matchId: string,
  client: RestClient = api,
  inspectSeq?: number,
): DewState {
  const lastSeq = useMatchStore((s) => s.lastSeq);
  const [state, setState] = useState<DewState>({ data: null, missing: false, error: null });
  const loaded = useRef(false);

  useEffect(() => {
    let active = true;
    const timer = setTimeout(
      async () => {
        try {
          const data = await client.getDewImpact(matchId, inspectSeq);
          if (!active) return;
          loaded.current = true;
          setState({ data, missing: false, error: null });
        } catch (error) {
          if (!active) return;
          if (error instanceof ApiError && error.status === 404) {
            setState({ data: null, missing: true, error: null });
          } else {
            setState((prev) => ({
              ...prev,
              missing: false,
              error: error instanceof ApiError ? error.message : "Something went wrong.",
            }));
          }
        }
      },
      loaded.current ? 150 : 0,
    );
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [matchId, lastSeq, inspectSeq, client]);

  return state;
}

/** Dedicated Dew Impact section for the Venue tab (PA.11, A0). */
export function DewImpactPanel({ matchId, client }: { matchId: string; client?: RestClient }) {
  const [inspectSeq, setInspectSeq] = useState<number | undefined>(undefined);
  const { data, missing, error } = useDewImpact(matchId, client, inspectSeq);

  if (missing) return null;
  if (error && !data) return <StateMessage tone="error" title="Dew Impact unavailable" body={error} />;
  if (!data) return <Skeleton className="h-96 w-full rounded-xl" />;

  const handleInspect = (nextSeq: number | undefined) => {
    setInspectSeq(nextSeq);
  };

  return <DewImpactView dew={data} isPinned={inspectSeq !== undefined} onInspectSeq={handleInspect} />;
}

export function DewImpactView({
  dew,
  isPinned = false,
  onInspectSeq,
}: {
  dew: DewImpact;
  isPinned?: boolean;
  onInspectSeq?: (seq: number | undefined) => void;
}) {
  const tz = dew.weather_metadata.timezone || "Asia/Kolkata";
  const color = BAND_COLOR[dew.category] ?? "var(--muted)";

  return (
    <section id="dew-impact" aria-label="Dew impact and moisture risk" className="space-y-4" data-testid="dew-impact-section">
      <Card className="rounded-xl shadow-none">
        <CardHeader
          title="Dew impact & moisture risk"
          className="[&_h2]:font-display [&_h2]:text-[22px] [&_h2]:leading-7 [&_h2]:font-bold [&_h2]:normal-case [&_h2]:text-text"
          aside={
            <div className="flex flex-wrap items-center justify-end gap-2">
              <span
                data-testid="dew-timestamp-badge"
                title={dew.timeline_note}
                className={cn(
                  "inline-flex items-center rounded border border-line px-2 py-1 text-[11px] font-semibold",
                  dew.timestamp_is_estimated ? "bg-surface-2 text-muted" : "bg-brand-soft text-brand",
                )}
              >
                {formatIstTime(dew.match_timestamp, tz)} IST ·{" "}
                {dew.timestamp_is_estimated ? "Estimated time" : "Verified milestone"}
              </span>
              <span
                data-testid="dew-model-label"
                className="rounded border border-line bg-surface-2 px-2 py-1 text-[11px] font-medium text-muted"
              >
                Historical model weather
              </span>
            </div>
          }
        />

        <div className="space-y-6 px-4 pb-5">
          {/* 1. Animated Dew-Risk Indicator + 5. Current weather context */}
          <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:gap-6">
            <div className="space-y-4">
              <RiskGauge dew={dew} color={color} tz={tz} />
              <ContextMetrics dew={dew} />
            </div>

            {/* 6. Explainable contributing factors */}
            <div className="min-w-0 border-t border-line pt-4 lg:border-t-0 lg:border-l lg:pt-0 lg:pl-6">
              <div className="flex items-baseline justify-between gap-2">
                <h3 className="font-display text-lg font-bold">Explainable risk breakdown</h3>
                <span className="tabular text-xs font-semibold text-muted" data-testid="dew-score">
                  {dew.score === null ? "Score unavailable" : `Heuristic score ${dew.score} / ${dew.max_score}`}
                </span>
              </div>
              <p className="mt-1 text-xs text-muted">
                Illustrative rule using temperature–dew point depression, wind below 5 km/h, and nighttime cooling (humidity shown as context only).
              </p>
              <FactorsList factors={dew.contributing_factors} />
            </div>
          </div>

          {/* 4. Replay-synchronized dew timeline */}
          <ReplayTimelineBar dew={dew} tz={tz} isPinned={isPinned} onInspectSeq={onInspectSeq} />

          {/* Interactive Low / Moderate / High comparison guide */}
          <DewScenarioGuide liveCategory={dew.category} />

          {/* 2. First & Second Innings comparison + 3. Temp vs Dew Point chart */}
          <div className="grid items-start gap-5 border-t border-line pt-4 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:gap-6">
            <div>
              <h3 className="font-display text-lg font-bold">Innings comparison</h3>
              <p className="mt-0.5 text-xs text-muted">
                Aggregated strictly from elapsed weather records up to the current replay point.
              </p>
              <InningsComparison summaries={dew.innings_summaries} tz={tz} />
            </div>
            <div className="min-w-0 border-t border-line pt-4 lg:border-t-0 lg:border-l lg:pt-0 lg:pl-6">
              <h3 className="font-display text-lg font-bold">Temperature vs dew point (°C)</h3>
              <p className="mt-0.5 text-xs text-muted">
                Closer curves (spread ≤ 5°C, especially ≤ 2°C) indicate higher condensation potential.
              </p>
              <TempDewChart series={dew.timeline_series} tz={tz} />
            </div>
          </div>

          {/* 6 (MT.6). Deterministic cricket tactical insights synced with match context */}
          <TacticalInsights dew={dew} />

          {/* 7. Timestamped on-field observations (strictly separate from model estimates) */}
          <OnFieldObservations dew={dew} tz={tz} />

          {/* 8. Estimate details and model limitations */}
          <AttributionAndLimitations dew={dew} tz={tz} />
        </div>
      </Card>
    </section>
  );
}

function RiskGauge({ dew, color, tz }: { dew: DewImpact; color: string; tz: string }) {
  const fraction = dew.score === null || dew.max_score === 0 ? 0 : Math.max(0, Math.min(1, dew.score / dew.max_score));
  const arcRadius = 42;
  const arcLength = Math.PI * arcRadius;
  const dashOffset = arcLength * (1 - fraction);
  const shouldPulse = dew.category === "Moderate" || dew.category === "High";

  return (
    <div
      className="flex items-center gap-4 rounded-xl border border-line bg-surface-2 p-3.5"
      data-testid="dew-risk-indicator"
      data-category={dew.category}
      title={BAND_HELP[dew.category] ?? ""}
    >
      <div className="relative flex shrink-0 flex-col items-center">
        <svg viewBox="0 0 100 58" className="h-14 w-24 overflow-visible" aria-hidden="true">
          <path
            d={`M ${50 - arcRadius} 50 A ${arcRadius} ${arcRadius} 0 0 1 ${50 + arcRadius} 50`}
            fill="none"
            stroke="var(--surface-3)"
            strokeWidth="8"
            strokeLinecap="round"
          />
          <path
            d={`M ${50 - arcRadius} 50 A ${arcRadius} ${arcRadius} 0 0 1 ${50 + arcRadius} 50`}
            fill="none"
            stroke={color}
            strokeWidth="8"
            strokeLinecap="round"
            strokeDasharray={arcLength}
            strokeDashoffset={dashOffset}
            className="transition-[stroke-dashoffset,stroke] duration-500 ease-out"
          />
        </svg>
        <span
          className={cn(
            "absolute bottom-1 inline-flex items-center justify-center rounded-full px-2 py-0.5 text-[11px] font-bold transition-colors duration-300",
            shouldPulse && "animate-[pulse-ring_2.2s_ease-out_infinite]",
          )}
          style={{ background: "var(--surface)", color, border: `1px solid ${color}` }}
        >
          <span className="size-1.5 rounded-full mr-1" style={{ background: color }} />
          <span data-testid="dew-risk-category">{dew.category}</span>
        </span>
      </div>

      <div className="min-w-0 space-y-1">
        <p className="text-xs font-semibold tracking-wide text-muted uppercase">Estimated Dew Risk</p>
        <p className="tabular font-display text-2xl leading-7 font-bold" style={{ color }}>
          {dew.category}
          {dew.dew_point_depression_c !== null && (
            <span className="ml-2 text-sm font-medium text-muted">
              Spread {dew.dew_point_depression_c.toFixed(1)}°C
            </span>
          )}
        </p>
        <p className="text-xs text-muted">
          {dew.current_innings_no ? `Innings ${dew.current_innings_no}` : "Pre-match"}
          {dew.current_over_label ? ` · Ball ${dew.current_over_label}` : ""} · Weather record{" "}
          <span className="tabular font-medium text-text">{formatIstTime(dew.observation_timestamp, tz)} IST</span>
        </p>
      </div>
    </div>
  );
}

function ContextMetrics({ dew }: { dew: DewImpact }) {
  const items: { testId: string; label: string; value: string; hint: string }[] = [
    {
      testId: "dew-humidity",
      label: "Humidity",
      value: dew.relative_humidity_pct === null ? "—" : `${Math.round(dew.relative_humidity_pct)}%`,
      hint: "Contextual only (excluded from score to avoid double-counting dew point).",
    },
    {
      testId: "dew-wind",
      label: "Wind speed",
      value: dew.wind_speed_kmh === null ? "—" : `${dew.wind_speed_kmh.toFixed(1)} km/h`,
      hint: "Surface wind below 5.0 km/h adds +1 risk point.",
    },
    {
      testId: "dew-cloud",
      label: "Cloud cover",
      value: dew.cloud_cover_pct === null ? "—" : `${Math.round(dew.cloud_cover_pct)}%`,
      hint: "Contextual cloud cover (%): clearer night skies usually allow stronger surface cooling.",
    },
    {
      testId: "dew-temp-dp",
      label: "Temp / Dew pt",
      value:
        dew.temperature_c === null || dew.dew_point_c === null
          ? "—"
          : `${dew.temperature_c.toFixed(1)}° / ${dew.dew_point_c.toFixed(1)}°`,
      hint: "Air temperature vs dew point temperature (°C).",
    },
  ];
  return (
    <dl className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 lg:grid-cols-2" data-testid="dew-context-metrics">
      {items.map((item) => (
        <div
          key={item.testId}
          data-testid={item.testId}
          title={item.hint}
          className="rounded-lg border border-line bg-surface-2 px-3 py-2"
        >
          <dt className="text-[11px] font-semibold text-muted">{item.label}</dt>
          <dd className="tabular font-display text-lg font-bold">{item.value}</dd>
        </div>
      ))}
    </dl>
  );
}

function FactorsList({ factors }: { factors: DewFactor[] }) {
  return (
    <ul className="mt-3 space-y-2.5" data-testid="dew-factors">
      {factors.map((f) => {
        const width = f.max_points > 0 ? Math.round((100 * f.points) / f.max_points) : 0;
        return (
          <li key={f.key} data-testid="dew-factor" data-key={f.key}>
            <div className="flex items-baseline justify-between gap-2 text-xs">
              <span className="font-semibold">{f.label}</span>
              <span className="tabular font-bold text-text">
                +{f.points} / {f.max_points}
              </span>
            </div>
            <p className="text-[11px] text-muted">{f.detail}</p>
            <div
              className="mt-1 h-1.5 overflow-hidden rounded-full bg-surface-3"
              role="meter"
              aria-label={f.label}
              aria-valuemin={0}
              aria-valuemax={f.max_points}
              aria-valuenow={f.points}
            >
              <div
                className={cn(
                  "h-full rounded-full transition-all duration-500",
                  f.triggered ? "bg-brand" : "bg-line",
                )}
                style={{ width: `${width}%` }}
              />
            </div>
          </li>
        );
      })}
    </ul>
  );
}

function ReplayTimelineBar({
  dew,
  tz,
  isPinned,
  onInspectSeq,
}: {
  dew: DewImpact;
  tz: string;
  isPinned: boolean;
  onInspectSeq?: (seq: number | undefined) => void;
}) {
  const maxAvailable = dew.store_last_seq;
  return (
    <div
      className="rounded-xl border border-line bg-surface-2 p-3.5"
      data-testid="dew-replay-timeline"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-bold">Replay-synchronized timeline</h3>
          <p className="text-xs text-muted">
            Reveals historical hours only up to the active replay position ({dew.last_seq} / {dew.total_deliveries} balls).
            {dew.timestamp_is_estimated
              ? " Ball clock is estimated between verified innings start and end times."
              : " Pre-match time uses the verified 19:30 IST start milestone."}
          </p>
        </div>
        {onInspectSeq && maxAvailable > 0 && (
          <div className="flex items-center gap-2">
            <label htmlFor="dew-seq-slider" className="text-xs font-semibold text-muted">
              Inspect ball
            </label>
            <input
              id="dew-seq-slider"
              data-testid="dew-seq-slider"
              type="range"
              min={0}
              max={maxAvailable}
              value={dew.last_seq}
              onChange={(e) => onInspectSeq(Number(e.target.value))}
              className="accent-brand"
            />
            {isPinned && (
              <button
                type="button"
                onClick={() => onInspectSeq(undefined)}
                className="rounded border border-line bg-surface px-2 py-0.5 text-[11px] font-semibold text-brand hover:border-brand"
              >
                Follow live ({maxAvailable})
              </button>
            )}
          </div>
        )}
      </div>

      <ol className="mt-3 flex flex-wrap gap-2" aria-label="Revealed hourly dew-risk progression">
        {dew.timeline_series.map((pt) => {
          const bandColor = BAND_COLOR[pt.category] ?? "var(--muted)";
          const active = pt.timestamp === dew.observation_timestamp;
          return (
            <li
              key={pt.timestamp}
              data-testid="dew-timeline-step"
              className={cn(
                "rounded-lg border px-2.5 py-1.5 text-xs transition-colors",
                active ? "border-brand bg-surface font-semibold" : "border-line bg-surface/60 text-muted",
              )}
            >
              <span className="tabular font-bold">{formatIstTime(pt.timestamp, tz)}</span>
              <span className="ml-1.5 inline-flex items-center gap-1 font-semibold" style={{ color: bandColor }}>
                <span className="size-1.5 rounded-full" style={{ background: bandColor }} aria-hidden />
                {pt.category}
              </span>
              {pt.dew_point_depression_c !== null && (
                <span className="tabular ml-1.5 text-[11px] text-faint">
                  Δ{pt.dew_point_depression_c.toFixed(1)}°C
                </span>
              )}
            </li>
          );
        })}
      </ol>
    </div>
  );
}

function InningsComparison({ summaries, tz }: { summaries: DewInningsSummary[]; tz: string }) {
  return (
    <div className="mt-3 space-y-2.5" data-testid="dew-innings-comparison">
      {summaries.map((s) => {
        const peakColor = s.peak_category ? BAND_COLOR[s.peak_category] ?? "var(--muted)" : "var(--muted)";
        return (
          <div
            key={s.innings_no}
            data-testid={`dew-innings-${s.innings_no}`}
            data-status={s.status}
            className="rounded-xl border border-line bg-surface-2 p-3"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-sm font-bold">
                Innings {s.innings_no} · {s.batting_team.short_name} batting
              </p>
              <span
                className="rounded border border-line bg-surface px-2 py-0.5 text-[11px] font-bold"
                style={{ color: peakColor }}
              >
                {s.status === "pending" ? "Pending" : s.peak_category ? `Peak ${s.peak_category} (${s.peak_score}/5)` : s.status}
              </span>
            </div>
            {s.status === "pending" ? (
              <p className="mt-1 text-xs text-muted">{s.note}</p>
            ) : (
              <dl className="mt-2 grid grid-cols-3 gap-2 text-xs">
                <div>
                  <dt className="text-muted">Min spread</dt>
                  <dd className="tabular font-bold">
                    {s.min_depression_c === null ? "—" : `${s.min_depression_c.toFixed(1)}°C`}
                  </dd>
                </div>
                <div>
                  <dt className="text-muted">Max RH (context)</dt>
                  <dd className="tabular font-bold">
                    {s.max_humidity_pct === null ? "—" : `${Math.round(s.max_humidity_pct)}%`}
                  </dd>
                </div>
                <div>
                  <dt className="text-muted">Elapsed window</dt>
                  <dd className="tabular font-bold">
                    {formatIstTime(s.started_at, tz)}–{s.elapsed_until ? formatIstTime(s.elapsed_until, tz) : "—"}
                  </dd>
                </div>
              </dl>
            )}
          </div>
        );
      })}
    </div>
  );
}

function TempDewChart({ series, tz }: { series: DewPointInTime[]; tz: string }) {
  const rows = series.map((p) => ({
    time: `${formatIstTime(p.timestamp, tz)}`,
    temp: p.temperature_c,
    dewPoint: p.dew_point_c,
    spread: p.dew_point_depression_c,
    category: p.category,
    score: p.score,
    humidity: p.relative_humidity_pct,
  }));

  return (
    <div className="mt-3" data-testid="dew-temp-chart" data-points={rows.length}>
      <div className="h-56 w-full">
        <ResponsiveContainer>
          <LineChart data={rows} margin={{ top: 8, right: 12, left: -18, bottom: 0 }}>
            <CartesianGrid stroke="var(--line)" strokeDasharray="3 3" strokeOpacity={0.5} />
            <XAxis dataKey="time" stroke="var(--faint)" fontSize={11} tickLine={false} />
            <YAxis stroke="var(--faint)" fontSize={11} tickLine={false} domain={["auto", "auto"]} unit="°" />
            <Tooltip content={<ChartTip />} />
            <Legend wrapperStyle={{ fontSize: 11 }} />
            <Line
              type="monotone"
              dataKey="temp"
              name="Air temp (°C)"
              stroke="var(--six)"
              strokeWidth={2.5}
              dot={{ r: 3.5 }}
              connectNulls={false}
            />
            <Line
              type="monotone"
              dataKey="dewPoint"
              name="Dew point (°C)"
              stroke="var(--brand)"
              strokeWidth={2.5}
              dot={{ r: 3.5 }}
              connectNulls={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

function ChartTip({ active, payload }: { active?: boolean; payload?: { payload: Record<string, unknown> }[] }) {
  if (!active || !payload?.length) return null;
  const r = payload[0].payload as {
    time: string;
    temp: number | null;
    dewPoint: number | null;
    spread: number | null;
    category: string;
    score: number | null;
    humidity: number | null;
  };
  return (
    <div className="rounded-lg border border-line bg-surface p-2 text-xs shadow-card">
      <p className="font-bold">{r.time} IST · {r.category}{r.score !== null ? ` (${r.score}/5)` : ""}</p>
      <p className="tabular text-muted">
        Temp {r.temp?.toFixed(1) ?? "—"}°C · Dew pt {r.dewPoint?.toFixed(1) ?? "—"}°C
      </p>
      <p className="tabular text-muted">
        Spread {r.spread?.toFixed(1) ?? "—"}°C · RH {r.humidity !== null ? `${Math.round(r.humidity)}%` : "—"}
      </p>
    </div>
  );
}

function TacticalInsights({ dew }: { dew: DewImpact }) {
  if (dew.tactical_implications.length === 0) return null;
  const activeInnings = dew.innings_summaries.find((s) => s.innings_no === dew.current_innings_no);
  const contextLabel = activeInnings
    ? `Innings ${activeInnings.innings_no} · ${activeInnings.batting_team.short_name} vs ${activeInnings.bowling_team.short_name}${dew.current_over_label ? ` (${dew.current_over_label} ov)` : ""}`
    : "Pre-match baseline";

  return (
    <div className="space-y-3 border-t border-line pt-4" data-testid="dew-tactical-insights">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h3 className="font-display text-lg font-bold">Tactical cricket insights</h3>
          <p className="mt-0.5 text-xs text-muted">
            Deterministic guidance from historical {dew.category} risk and current match state — never assumes second-innings dew or causal ball outcomes.
          </p>
        </div>
        <span className="rounded border border-line bg-surface-2 px-2 py-0.5 text-[11px] font-semibold text-muted">
          {contextLabel}
        </span>
      </div>
      <div className="grid gap-2.5 sm:grid-cols-2 xl:grid-cols-3">
        {dew.tactical_implications.map((item) => (
          <div
            key={item.area}
            data-testid="dew-tactical-card"
            className="rounded-xl border border-line bg-surface-2 p-3"
          >
            <p className="text-xs font-bold text-brand">{item.area}</p>
            <p className="mt-1 text-xs leading-relaxed text-text">{item.guidance}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

function OnFieldObservations({ dew, tz }: { dew: DewImpact; tz: string }) {
  return (
    <div
      className="rounded-xl border border-dashed border-line bg-surface-2/70 p-3.5"
      data-testid="dew-observations-box"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-bold">On-field observations (separate from model estimates)</h3>
        <span className="rounded border border-line bg-surface px-2 py-0.5 text-[11px] font-semibold text-muted">
          {dew.observations.length > 0 ? "Verified" : "Unconfirmed"}
        </span>
      </div>
      {dew.observations.length === 0 ? (
        <p className="mt-1.5 text-sm font-medium text-text" data-testid="dew-observations-status">
          {dew.observations_status}
        </p>
      ) : (
        <ul className="mt-2 space-y-2" data-testid="dew-observations-list">
          {dew.observations.map((obs) => (
            <li key={`${obs.timestamp}-${obs.summary}`} className="rounded-lg border border-line bg-surface p-2.5 text-xs">
              <p className="font-bold">
                {formatIstTime(obs.timestamp, tz)} IST
                {obs.innings_no ? ` · Innings ${obs.innings_no}` : ""}
                {obs.over_ref ? ` (Over ${obs.over_ref})` : ""}
              </p>
              <p className="mt-1 text-text">{obs.summary}</p>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function AttributionAndLimitations({ dew, tz }: { dew: DewImpact; tz: string }) {
  const m = dew.weather_metadata;
  return (
    <div className="space-y-2 border-t border-line pt-4 text-xs text-muted" data-testid="dew-attribution">
      <p className="font-semibold text-text">{m.data_type_label}</p>
      <p>
        Historical weather estimate: grid {m.returned_latitude.toFixed(4)}, {m.returned_longitude.toFixed(4)} vs
        stadium {m.requested_latitude.toFixed(4)}, {m.requested_longitude.toFixed(4)};{" "}
        {formatIstTime(dew.observation_timestamp, tz)} IST snapshot.
      </p>
      <ul className="list-disc space-y-0.5 pl-4 text-[11px] leading-relaxed text-faint">
        {dew.limitations.map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
    </div>
  );
}
