"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Line, LineChart, ReferenceArea, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import type { BattingRow, BowlingRow, InningsReport, Partnership, ReportPhase, TurningPoint } from "@/entities";
import { ApiError, api, type RestClient } from "@/shared/api/rest";
import { cn } from "@/shared/lib/cn";
import { DERIVED_REFRESH_MS } from "@/shared/lib/config";
import { bandColor } from "@/shared/lib/pressure";
import { Card, CardHeader } from "@/shared/ui/Card";
import { InningsSwitch } from "@/shared/ui/InningsSwitch";
import { PlayerName } from "@/shared/ui/PlayerName";
import { Skeleton } from "@/shared/ui/Skeleton";
import { StateMessage } from "@/shared/ui/StateMessage";
import { useMatchStore } from "@/stores/matchStore";
import { usePlayerCard } from "@/stores/playerCardStore";

import { shareReport, type ShareDeps } from "./shareCard";

const panel = "min-w-0 rounded-xl shadow-none";
const title = "[&_h2]:font-display [&_h2]:text-[22px] [&_h2]:leading-7 [&_h2]:font-bold [&_h2]:normal-case [&_h2]:text-text";

interface ReportState {
  data: InningsReport | null;
  /** No innings (or not the picked one) has finished yet: the API answered 409. */
  notReady: boolean;
  error: string | null;
}

/** Loads the report for `innings` (latest finished when `null`), refreshing as balls arrive. */
export function useInningsReport(
  matchId: string,
  innings: number | null,
  client: RestClient = api,
  refreshMs: number = DERIVED_REFRESH_MS,
): ReportState {
  const lastSeq = useMatchStore((s) => s.lastSeq);
  const [state, setState] = useState<ReportState>({ data: null, notReady: false, error: null });
  // The innings last loaded ("latest" is null): a newly picked innings loads at once,
  // live refreshes of the same one are throttled.
  const loadedFor = useRef<number | null | undefined>(undefined);

  useEffect(() => {
    let current = true;
    const timer = setTimeout(
      async () => {
        try {
          const data = await client.getReport(matchId, innings ?? undefined);
          if (!current) return;
          loadedFor.current = innings;
          setState({ data, notReady: false, error: null });
        } catch (error) {
          if (!current) return;
          if (error instanceof ApiError && error.status === 409) {
            setState({ data: null, notReady: true, error: null });
          } else {
            setState((s) => ({ ...s, error: error instanceof ApiError ? error.message : "Something went wrong." }));
          }
        }
      },
      loadedFor.current === innings ? refreshMs : 0,
    );
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [matchId, innings, lastSeq, client, refreshMs]);

  return state;
}

/** Post-innings report (A4, ADR 0011): one page per finished innings. */
export function InningsReportPanel({ matchId, client }: { matchId: string; client?: RestClient }) {
  const [picked, setPicked] = useState<number | null>(null);
  const { data, notReady, error } = useInningsReport(matchId, picked, client);
  if (notReady) {
    return (
      <StateMessage
        title="The report is ready when the innings ends"
        body="Each innings gets its own report: phases, pressure, turning points and the best performers."
      />
    );
  }
  if (error && !data) return <StateMessage tone="error" title="Report unavailable" body={error} />;
  if (!data) return <Skeleton className="h-96 w-full rounded-2xl" />;
  return <InningsReportView report={data} matchId={matchId} onPick={setPicked} />;
}

export function InningsReportView({
  report,
  matchId,
  onPick,
  shareDeps,
}: {
  report: InningsReport;
  matchId: string;
  onPick?: (innings: number) => void;
  shareDeps?: ShareDeps;
}) {
  const open = (id: string) => usePlayerCard.getState().open(id);
  return (
    <div className="space-y-6" data-testid="innings-report" data-innings={report.innings_no}>
      {report.ready_innings.length > 1 && onPick && (
        <InningsSwitch
          options={report.ready_innings.map((n) => ({
            innings_no: n,
            label: `${n === 1 ? "1st" : "2nd"} innings`,
            score: n === report.innings_no ? `${report.summary.runs}/${report.summary.wickets}` : "Report",
          }))}
          value={report.innings_no}
          onChange={onPick}
        />
      )}
      <Summary report={report} shareDeps={shareDeps} />
      <Phases phases={report.phases} />
      <TurningPoints points={report.turning_points} matchId={matchId} open={open} />
      <Performers batters={report.top_batters} bowlers={report.top_bowlers} open={open} />
      {report.best_partnership && <BestPartnership p={report.best_partnership} open={open} />}
      <div className="grid items-start gap-4 lg:grid-cols-2 lg:gap-6">
        <PressureSection report={report} />
        <Zones report={report} />
      </div>
      <ComingLater items={report.coming_later} />
    </div>
  );
}

function Summary({ report, shareDeps }: { report: InningsReport; shareDeps?: ShareDeps }) {
  const s = report.summary;
  return (
    <section className="border-b border-line pb-4" data-testid="report-summary">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="font-display text-[28px] leading-8 font-bold">
            Completed innings report · {s.batting_team.short_name}{report.innings_no === 2 ? " chase" : ""}
          </h1>
          <p className="mt-1 text-xs font-semibold text-muted">
            {report.innings_no === 1 ? "1st" : "2nd"} innings report · {s.batting_team.name}
          </p>
        </div>
        <ShareButton report={report} deps={shareDeps} />
      </div>
      <p className="tabular mt-2 flex flex-wrap items-baseline gap-x-2 gap-y-1">
        <span className="font-display text-[40px] leading-none font-bold">
          {s.runs}/{s.wickets}
        </span>
        <span className="text-sm text-muted">
          ({s.overs} ov · RR {s.run_rate} · extras {s.extras})
        </span>
      </p>
      <p className="mt-1 text-sm font-bold text-brand" data-testid="report-outcome">
        {s.outcome}
      </p>
    </section>
  );
}

/** Shares the report as a PNG, or downloads it where sharing files is not supported (PA.5). */
function ShareButton({ report, deps }: { report: InningsReport; deps?: ShareDeps }) {
  const [state, setState] = useState<"idle" | "busy" | "downloaded" | "shared" | "failed">("idle");
  const share = async () => {
    setState("busy");
    try {
      setState(await shareReport(report, deps));
    } catch (error) {
      // Closing the share sheet is not a failure.
      setState(error instanceof DOMException && error.name === "AbortError" ? "idle" : "failed");
    }
  };
  const note = { downloaded: "Image saved", shared: "Shared", failed: "Could not make the image" } as const;
  return (
    <div className="flex shrink-0 items-center gap-2">
      {state !== "idle" && state !== "busy" && (
        <span className={cn("text-xs", state === "failed" ? "text-wicket" : "text-muted")} role="status">
          {note[state]}
        </span>
      )}
      <button
        type="button"
        onClick={() => void share()}
        disabled={state === "busy"}
        className="rounded-lg bg-brand px-3.5 py-2 text-sm font-semibold text-on-brand hover:brightness-110 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand disabled:opacity-50"
        data-testid="report-share"
        title="Share report as PNG"
      >
        {state === "busy" ? "Preparing…" : "Share"}
      </button>
    </div>
  );
}

const PHASE_LABELS: Record<string, string> = { powerplay: "Powerplay", middle: "Middle overs", death: "Death overs" };

export function phaseLabel(p: Pick<ReportPhase, "name" | "first_over" | "last_over">): string {
  return `${PHASE_LABELS[p.name] ?? p.name} (${p.first_over}–${p.last_over})`;
}

function Phases({ phases }: { phases: ReportPhase[] }) {
  return (
    <Card className={panel}>
      <CardHeader title="Phase breakdown" className={title} />
      <div className="overflow-x-auto px-4 pb-3">
        <table className="w-full text-sm" data-testid="report-phases">
          <thead>
            <tr className="border-b border-line text-left text-[11px] text-muted">
              <th className="py-1.5 font-semibold">Phase</th>
              <th className="py-1.5 text-right font-semibold">Runs</th>
              <th className="py-1.5 text-right font-semibold">Wkts</th>
              <th className="py-1.5 text-right font-semibold">RR</th>
              <th className="py-1.5 text-right font-semibold">Dots</th>
              <th className="py-1.5 text-right font-semibold">4s/6s</th>
            </tr>
          </thead>
          <tbody className="tabular divide-y divide-line">
            {phases.map((p) => (
              <tr key={p.name} data-testid="report-phase" data-phase={p.name}>
                <td className="py-2 pr-2">
                  <span className="block font-semibold">{PHASE_LABELS[p.name] ?? p.name}</span>
                  <span className="text-[11px] text-faint">
                    overs {p.first_over}–{p.last_over}
                    {p.overs !== "0.0" && Number(p.overs) < p.last_over - p.first_over + 1 && (
                      <span className="block">{p.overs} played</span>
                    )}
                  </span>
                </td>
                {p.overs === "0.0" ? (
                  <td colSpan={5} className="py-2 text-right text-xs text-faint">
                    Not reached
                  </td>
                ) : (
                  <>
                    <td className="py-2 text-right font-bold">{p.runs}</td>
                    <td className="py-2 text-right">{p.wickets}</td>
                    <td className="py-2 text-right">{p.run_rate ?? "—"}</td>
                    <td className="py-2 text-right">{p.dot_pct === null ? "—" : `${p.dot_pct}%`}</td>
                    <td className="py-2 text-right">
                      {p.fours}/{p.sixes}
                    </td>
                  </>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

const axis = { stroke: "var(--faint)", fontSize: 11, tickLine: false, axisLine: false } as const;

function PressureSection({ report }: { report: InningsReport }) {
  const { bands, points, peak, high_pct, high_bands } = report.pressure;
  if (points.length === 0) return null;
  const rows = points.map((p) => ({ ...p, over: Math.round((p.legal_ball / 6) * 100) / 100 }));
  return (
    <Card className={panel} data-testid="report-pressure">
      <CardHeader title="Pressure Index" className={title} />
      <div className="px-4 pb-4">
        <p className="text-sm" data-testid="report-pressure-facts">
          {peak && (
            <>
              Peak <span className="font-black">{peak.pi}</span> ({peak.band}) after {peak.overs} overs
            </>
          )}
          {high_pct !== null && (
            <span className="text-muted">
              {" "}
              · {high_pct}% of balls in {high_bands.join(" or ")}
            </span>
          )}
        </p>
        <div className="mt-2 h-40" data-testid="report-pressure-chart" data-points={rows.length}>
          <ResponsiveContainer>
            <LineChart data={rows} margin={{ top: 6, right: 6, left: -24, bottom: 0 }}>
              {bands.map((b, i) => (
                <ReferenceArea
                  key={b.name}
                  y1={b.min}
                  y2={i === bands.length - 1 ? 100 : bands[i + 1].min}
                  fill={bandColor(bands, b.name)}
                  fillOpacity={0.08}
                  stroke="none"
                  ifOverflow="hidden"
                />
              ))}
              <XAxis dataKey="over" type="number" domain={[0, "dataMax"]} allowDecimals={false} {...axis} />
              <YAxis domain={[0, 100]} ticks={[0, 50, 100]} {...axis} />
              <Tooltip
                formatter={(v) => [v, "PI"]}
                labelFormatter={(_, p) => (p?.[0] ? `${p[0].payload.overs} ov · ${p[0].payload.band}` : "")}
                contentStyle={{ background: "var(--surface)", border: "1px solid var(--line)", borderRadius: 12, fontSize: 12 }}
              />
              <Line type="linear" dataKey="pi" stroke="var(--brand)" strokeWidth={2} dot={false} isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>
    </Card>
  );
}

/** Change in percentage points for the batting side’s win chance. */
export function swingText(change: number): string {
  const sign = change > 0 ? "+" : change < 0 ? "−" : "";
  return `${sign}${Math.abs(change).toFixed(1)} pp`;
}

function TurningPoints({
  points,
  matchId,
  open,
}: {
  points: TurningPoint[];
  matchId: string;
  open: (id: string) => void;
}) {
  if (points.length === 0) return null;
  return (
    <section>
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="font-display text-[22px] leading-7 font-bold">Critical turning points</h2>
        <span className="text-xs text-muted">Batting side’s win chance · formula estimate</span>
      </div>
      <ol className="space-y-2" data-testid="turning-points">
        {points.map((t) => (
          <li
            key={t.seq}
            className={cn(
              "flex gap-2 rounded-r-lg border-l-2 bg-surface px-3 py-3 sm:gap-4",
              t.change_pct < 0 ? "border-wicket" : "border-brand",
            )}
            data-testid="turning-point"
            data-seq={t.seq}
          >
            <div className="flex w-14 shrink-0 flex-col gap-0.5 sm:w-20">
              <span className="tabular font-mono text-xs font-medium text-muted">{t.label}</span>
              <span
                className={cn("tabular text-sm leading-5 font-bold", t.change_pct < 0 ? "text-wicket" : "text-brand")}
                data-testid="turning-swing"
              >
                {swingText(t.change_pct)}
              </span>
            </div>
            <div className="min-w-0 flex-1">
              <p className="line-clamp-3 text-sm leading-snug" title={t.text}>
                {t.text}
              </p>
              <p className="mt-0.5 flex flex-wrap items-baseline gap-x-1 text-xs text-muted">
                <PlayerName name={t.bowler} onOpen={() => open(t.bowler_id)} className="font-semibold" />
                <span>to</span>
                <PlayerName name={t.batter} onOpen={() => open(t.batter_id)} className="font-semibold" />
                <span>
                  · {t.score} · {Math.round(t.before_pct)}% → {Math.round(t.after_pct)}%
                </span>
              </p>
            </div>
            {t.placed && (
              <Link
                href={`/matches/${matchId}/field?ball=${t.seq}`}
                className="shrink-0 self-start rounded border border-line px-2 py-1 text-[11px] font-semibold text-brand hover:border-brand"
                data-testid="turning-field-link"
              >
                Field
              </Link>
            )}
          </li>
        ))}
      </ol>
    </section>
  );
}

function Performers({
  batters,
  bowlers,
  open,
}: {
  batters: BattingRow[];
  bowlers: BowlingRow[];
  open: (id: string) => void;
}) {
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <Card className={panel}>
        <CardHeader title="Top batters" className={title} />
        <ul className="divide-y divide-line px-4 pb-2" data-testid="report-batters">
          {batters.map((b) => (
            <li key={b.id} className="flex items-baseline justify-between gap-2 py-2">
              <PlayerName name={b.name} onOpen={() => open(b.id)} className="font-semibold" />
              <span className="tabular shrink-0 text-sm">
                <span className="font-black">
                  {b.runs}
                  {!b.is_out && "*"}
                </span>{" "}
                <span className="text-muted">
                  ({b.balls}) · SR {b.strike_rate}
                </span>
              </span>
            </li>
          ))}
        </ul>
      </Card>
      <Card className={panel}>
        <CardHeader title="Top bowlers" className={title} />
        <ul className="divide-y divide-line px-4 pb-2" data-testid="report-bowlers">
          {bowlers.map((b) => (
            <li key={b.id} className="flex items-baseline justify-between gap-2 py-2">
              <PlayerName name={b.name} onOpen={() => open(b.id)} className="font-semibold" />
              <span className="tabular shrink-0 text-sm">
                <span className="font-black">
                  {b.wickets}/{b.runs}
                </span>{" "}
                <span className="text-muted">
                  ({b.overs}) · Econ {b.economy}
                </span>
              </span>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}

function BestPartnership({ p, open }: { p: Partnership; open: (id: string) => void }) {
  return (
    <Card className={`${panel} p-4`} data-testid="report-partnership">
      <p className="text-xs font-semibold tracking-wide text-muted uppercase">Best partnership</p>
      <p className="mt-1 flex flex-wrap items-baseline gap-x-1.5 text-sm">
        <span className="tabular text-xl font-black">{p.runs}</span>
        <span className="text-muted">({p.balls} balls)</span>
        <PlayerName name={p.batter_a.name} onOpen={() => open(p.batter_a.id)} className="font-semibold" />
        <span className="text-muted">and</span>
        <PlayerName name={p.batter_b.name} onOpen={() => open(p.batter_b.id)} className="font-semibold" />
      </p>
    </Card>
  );
}

function Zones({ report }: { report: InningsReport }) {
  return (
    <Card className={panel}>
      <CardHeader title="Where the runs came" className={title} />
      <div className="px-4 pb-4">
        {!report.has_placement || report.top_zones.length === 0 ? (
          <p className="text-sm text-muted">No shot placement in the data for this innings.</p>
        ) : (
          <ol className="space-y-2" data-testid="report-zones">
            {report.top_zones.map((z) => (
              <li key={z.zone} className="text-sm">
                <p className="flex justify-between">
                  <span className="font-semibold">{z.name}</span>
                  <span className="tabular text-muted">
                    <span className="font-bold text-text">{z.runs}</span> runs · {z.boundaries} boundar
                    {z.boundaries === 1 ? "y" : "ies"}
                  </span>
                </p>
                <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-surface-3">
                  <div className="h-full rounded-full bg-brand" style={{ width: `${z.runs_pct}%` }} />
                </div>
              </li>
            ))}
          </ol>
        )}
      </div>
    </Card>
  );
}

function ComingLater({ items }: { items: string[] }) {
  if (items.length === 0) return null;
  return (
    <div className="rounded-lg border border-line bg-surface-2 p-4 text-sm text-muted" data-testid="report-coming-later">
      <p className="font-semibold text-text">Coming later</p>
      <ul className="mt-1 list-disc pl-5">
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </div>
  );
}
