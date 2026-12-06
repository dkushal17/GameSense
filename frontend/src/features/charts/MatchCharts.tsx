"use client";

import { useMemo } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { Charts } from "@/entities";
import { teamColors } from "@/shared/lib/teamColors";
import { Card, CardHeader } from "@/shared/ui/Card";
import { Skeleton } from "@/shared/ui/Skeleton";
import { StateMessage } from "@/shared/ui/StateMessage";
import { useMatchStore } from "@/stores/matchStore";

import { type OverRow, overRows, wormRows } from "./series";

const WICKET = "var(--wicket)";
const panel = "min-w-0 rounded-xl shadow-none";
const title = "[&_h2]:font-display [&_h2]:text-[22px] [&_h2]:leading-7 [&_h2]:font-bold [&_h2]:normal-case [&_h2]:text-text";
const axis = { stroke: "var(--faint)", fontSize: 11, tickLine: false, axisLine: false } as const;
const tooltipStyle = {
  contentStyle: {
    background: "var(--surface)",
    border: "1px solid var(--line)",
    borderRadius: 12,
    fontSize: 12,
    color: "var(--text)",
  },
  labelStyle: { color: "var(--muted)", fontWeight: 600 },
  labelFormatter: (over: unknown) => `Over ${String(over)}`,
} as const;

/** Manhattan, worm and run-rate graph for both innings (B6). */
export function MatchCharts() {
  const charts = useMatchStore((s) => s.charts);
  if (!charts) {
    return (
      <div className="space-y-4" aria-busy="true">
        <Skeleton className="h-64 w-full rounded-2xl" />
        <Skeleton className="h-64 w-full rounded-2xl" />
      </div>
    );
  }
  return <MatchChartsView charts={charts} />;
}

export function MatchChartsView({ charts }: { charts: Charts }) {
  const rows = useMemo(() => overRows(charts), [charts]);
  if (charts.innings.length === 0) {
    return <StateMessage title="No overs bowled yet" body="Charts draw themselves over by over." />;
  }
  const [first, second] = charts.innings;
  const name1 = first.team.short_name;
  const name2 = second?.team.short_name ?? "";
  const hasSecond = Boolean(second);
  // Team jersey colours (ADR 0007).
  const COLORS = {
    first: name1 === "GT" ? "var(--gt-series)" : teamColors(first.team).primary,
    second: name2 === "GT" ? "var(--gt-series)" : second ? teamColors(second.team).primary : "var(--brand-2)",
  };

  return (
    <div className="grid gap-4 lg:grid-cols-2 lg:gap-6" data-testid="charts">
      <Card className={panel}>
        <CardHeader title="Manhattan · runs per over" aside={<WicketKey />} className={title} />
        <div className="h-60 px-1 pb-3 sm:h-68">
          <ResponsiveContainer>
            <BarChart data={rows} barGap={1} margin={{ top: 16, right: 8, left: -18, bottom: 0 }}>
              <CartesianGrid vertical={false} stroke="var(--line)" />
              <XAxis dataKey="over" {...axis} />
              <YAxis {...axis} allowDecimals={false} />
              <Tooltip {...tooltipStyle} cursor={{ fill: "var(--surface-2)" }} />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Bar dataKey="runs1" name={name1} fill={COLORS.first} radius={[4, 4, 0, 0]} isAnimationActive={false} label={wicketMarker(rows, "wkts1")} />
              {hasSecond && (
                <Bar dataKey="runs2" name={name2} fill={COLORS.second} radius={[4, 4, 0, 0]} isAnimationActive={false} label={wicketMarker(rows, "wkts2")} />
              )}
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Card>

      <Card className={panel}>
        <CardHeader title="Worm · cumulative runs" aside={<WicketKey />} className={title} />
        <div className="h-60 px-1 pb-3 sm:h-68">
          <ResponsiveContainer>
            <LineChart data={wormRows(rows, charts.innings.length)} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
              <CartesianGrid vertical={false} stroke="var(--line)" />
              <XAxis dataKey="over" {...axis} />
              <YAxis {...axis} allowDecimals={false} />
              <Tooltip {...tooltipStyle} />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Line type="monotone" dataKey="total1" name={name1} stroke={COLORS.first} strokeWidth={2.5} dot={wicketDot("wkts1")} connectNulls={false} isAnimationActive={false} />
              {hasSecond && (
                <Line type="monotone" dataKey="total2" name={name2} stroke={COLORS.second} strokeWidth={2.5} dot={wicketDot("wkts2")} connectNulls={false} isAnimationActive={false} />
              )}
            </LineChart>
          </ResponsiveContainer>
        </div>
      </Card>

      <Card className={`${panel} lg:col-span-2`}>
        <CardHeader title="Run rate" aside={<span className="text-xs text-muted">Runs per over</span>} className={title} />
        <div className="h-60 px-1 pb-3">
          <ResponsiveContainer>
            <LineChart data={rows} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
              <CartesianGrid vertical={false} stroke="var(--line)" />
              <XAxis dataKey="over" {...axis} />
              <YAxis {...axis} />
              <Tooltip {...tooltipStyle} />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Line dataKey="crr1" name={`${name1} CRR`} stroke={COLORS.first} strokeWidth={2} dot={false} isAnimationActive={false} />
              {hasSecond && (
                <>
                  <Line dataKey="crr2" name={`${name2} CRR`} stroke={COLORS.second} strokeWidth={2} dot={false} isAnimationActive={false} />
                  <Line dataKey="rrr2" name={`${name2} RRR`} stroke="var(--brand)" strokeWidth={2} strokeDasharray="5 4" dot={false} isAnimationActive={false} />
                </>
              )}
            </LineChart>
          </ResponsiveContainer>
        </div>
      </Card>
    </div>
  );
}

function WicketKey() {
  return (
    <span className="flex items-center gap-1.5 text-[11px] text-muted">
      <span className="size-2 rounded-full bg-wicket" /> wicket
    </span>
  );
}

interface LabelProps {
  x?: number | string;
  y?: number | string;
  width?: number | string;
  index?: number;
}

/** Red dots above a Manhattan bar, one per wicket in that over. */
function wicketMarker(rows: OverRow[], key: "wkts1" | "wkts2") {
  const Marker = (props: LabelProps) => {
    const wickets = props.index === undefined ? 0 : (rows[props.index]?.[key] ?? 0);
    const x = Number(props.x ?? 0) + Number(props.width ?? 0) / 2;
    const y = Number(props.y ?? 0);
    if (!wickets) return <g />;
    return (
      <g aria-label={`${wickets} wicket${wickets > 1 ? "s" : ""}`}>
        {Array.from({ length: wickets }, (_, i) => (
          <circle key={i} cx={x} cy={y - 6 - i * 7} r={3} fill={WICKET} />
        ))}
      </g>
    );
  };
  return Marker;
}

/** Worm dots only where wickets fell. */
function wicketDot(key: "wkts1" | "wkts2") {
  const Dot = (props: { cx?: number; cy?: number; payload?: Record<string, number | null>; index?: number }) => {
    const wickets = props.payload?.[key] ?? 0;
    if (!wickets || props.cx === undefined || props.cy === undefined) return <g key={props.index} />;
    return <circle key={props.index} cx={props.cx} cy={props.cy} r={4.5} fill={WICKET} stroke="var(--surface)" strokeWidth={2} />;
  };
  return Dot;
}
