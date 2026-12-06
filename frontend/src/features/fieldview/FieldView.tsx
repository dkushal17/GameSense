"use client";

import { useMemo, useState } from "react";

import type { FieldBall, FieldView as FieldViewData } from "@/entities";
import type { FieldViewQuery, RestClient } from "@/shared/api/rest";
import { cn } from "@/shared/lib/cn";
import { plural } from "@/shared/lib/format";
import { Card, CardHeader } from "@/shared/ui/Card";
import { Skeleton } from "@/shared/ui/Skeleton";
import { StateMessage } from "@/shared/ui/StateMessage";
import { useMatchStore } from "@/stores/matchStore";

import { OUTCOMES, outcomeLabel } from "./geometry";
import { Ground, type Hand, MarkerIcon } from "./Ground";
import { useFieldView } from "./useFieldView";

const OUTCOME_FILTERS = [
  { id: "all", label: "All outcomes" },
  { id: "runs", label: "1–3 runs" },
  { id: "boundaries", label: "Boundaries" },
  { id: "fours", label: "Fours" },
  { id: "sixes", label: "Sixes" },
  { id: "wickets", label: "Wickets" },
  { id: "dots", label: "Dots" },
] as const;

const capitalise = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

/** Live Field View (B7): where every ball went, placed from match commentary (ADR 0009). */
export function FieldView({ matchId, ball, client }: { matchId: string; ball?: number; client?: RestClient }) {
  const ballInnings = useMatchStore((s) => s.balls.find((b) => b.seq === ball)?.innings_no);
  const lastSeq = useMatchStore((s) => s.lastSeq);
  const [query, setQuery] = useState<FieldViewQuery>({});
  const [zone, setZone] = useState<number | null>(null);
  const [asList, setAsList] = useState(false);
  const { data, error, loading } = useFieldView(matchId, { ...query, innings: query.innings ?? ballInnings }, client);
  const [seenSeq, setSeenSeq] = useState(lastSeq);
  // Animate only balls that arrive while the page is open.
  const newest = data && data.last_seq > seenSeq ? data.last_seq : null;
  if (data && data.last_seq < seenSeq) setSeenSeq(data.last_seq); // replay restarted

  const update = (patch: FieldViewQuery) => {
    setZone(null);
    setQuery((q) => ({ ...q, ...patch }));
  };

  if (!data) {
    if (error) return <StateMessage tone="error" title="Couldn't load the Field View" body={error} />;
    return <Skeleton className="aspect-square w-full max-w-[560px] rounded-full" aria-busy={loading} />;
  }
  if (!data.has_placement) return <NoCommentary />;
  if (data.innings_no === null) {
    return <StateMessage title="Field View starts with the first ball" body="Press play or Next ball below." />;
  }

  const batter = data.batters.find((b) => b.id === query.batter);
  const hand: Hand = batter ? (batter.left_handed ? "left" : "right") : null;

  return (
    <div className="space-y-4" data-testid="fieldview">
      <Filters view={data} query={query} onChange={update} />
      <div className="grid items-start gap-4 lg:grid-cols-12 lg:gap-6">
        <Card className="min-w-0 rounded-xl p-3 shadow-none sm:p-4 lg:col-span-7">
          <h1 className="font-display text-[22px] leading-7 font-bold">Shot paths &amp; scoring zones</h1>
          <div className="mt-1.5 flex flex-wrap items-center justify-between gap-2">
            <p className="tabular text-xs text-muted" data-testid="fieldview-summary">
              {data.placed_balls} of {data.total_balls} balls placed
              {data.unplaced_runs > 0 && ` · ${plural(data.unplaced_runs, "unplaced batter run")}`}
            </p>
            <span className="rounded border border-line bg-surface-2 px-2 py-1 text-[11px] text-muted">
              Approximate · from commentary
            </span>
          </div>
          <Ground
            view={data}
            hand={hand}
            highlight={ball ?? null}
            newest={newest}
            selectedZone={zone}
            onSelectZone={setZone}
          />
          {data.boundary && <BoundaryStrip boundary={data.boundary} />}
          <Legend hand={hand} />
        </Card>
        <div className="min-w-0 space-y-4 lg:col-span-5">
          {zone !== null ? (
            <ZoneCard view={data} zone={zone} hand={hand} onClose={() => setZone(null)} />
          ) : (
            <ZoneTable view={data} hand={hand} onSelect={setZone} />
          )}
          <Card className="rounded-xl shadow-none">
            <CardHeader
              title="All balls"
              aside={
                <button
                  type="button"
                  onClick={() => setAsList((v) => !v)}
                  aria-expanded={asList}
                  className="rounded-lg border border-line px-3 py-1.5 text-xs font-semibold text-brand hover:bg-surface-2"
                >
                  {asList ? "Hide list" : "Show as list"}
                </button>
              }
            />
            {asList && <BallList balls={data.balls} />}
          </Card>
        </div>
      </div>
    </div>
  );
}

function NoCommentary() {
  return (
    <StateMessage
      title="No commentary for this match yet"
      body={
        <>
          The Field View places each ball from its commentary (for example &ldquo;driven through cover&rdquo;).
          This match&apos;s data has no commentary, so paste it into{" "}
          <code className="text-text">backend/data/commentary/&lt;match&gt;.txt</code> and restart the backend.
          See the README section &ldquo;Field View&rdquo;.
        </>
      }
    />
  );
}

function Filters({
  view,
  query,
  onChange,
}: {
  view: FieldViewData;
  query: FieldViewQuery;
  onChange: (patch: FieldViewQuery) => void;
}) {
  const select =
    "h-9 min-w-0 max-w-full rounded-lg border border-line bg-surface px-2 text-[13px] font-medium text-text focus-visible:ring-2 focus-visible:ring-brand focus-visible:outline-none";
  return (
    <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Field View filters">
      <div className="flex gap-1 rounded-lg border border-line bg-surface p-0.5" role="tablist" aria-label="Innings">
        {view.innings.map((n) => (
          <button
            key={n}
            type="button"
            role="tab"
            aria-selected={view.innings_no === n}
            onClick={() => onChange({ innings: n, batter: undefined, bowler: undefined })}
            className={cn(
              "rounded-md px-3 py-1.5 text-xs font-semibold",
              view.innings_no === n ? "bg-brand-soft text-brand" : "text-muted hover:bg-surface-2",
            )}
          >
            {n === 1 ? "1st" : n === 2 ? "2nd" : `${n}th`} innings
          </button>
        ))}
      </div>
      <label className="sr-only" htmlFor="fv-batter">Batter</label>
      <select id="fv-batter" className={select} value={query.batter ?? ""} onChange={(e) => onChange({ batter: e.target.value || undefined })}>
        <option value="">All batters</option>
        {view.batters.map((p) => (
          <option key={p.id} value={p.id}>
            {p.name}
            {p.left_handed ? " (LH)" : ""}
          </option>
        ))}
      </select>
      <label className="sr-only" htmlFor="fv-bowler">Bowler</label>
      <select id="fv-bowler" className={select} value={query.bowler ?? ""} onChange={(e) => onChange({ bowler: e.target.value || undefined })}>
        <option value="">All bowlers</option>
        {view.bowlers.map((p) => (
          <option key={p.id} value={p.id}>
            {p.name}
          </option>
        ))}
      </select>
      <label className="sr-only" htmlFor="fv-phase">Phase</label>
      <select id="fv-phase" className={select} value={query.phase ?? ""} onChange={(e) => onChange({ phase: e.target.value || undefined })}>
        <option value="">All overs</option>
        {view.phases.map((p) => (
          <option key={p} value={p}>
            {capitalise(p)}
          </option>
        ))}
      </select>
      <label className="sr-only" htmlFor="fv-outcome">Outcome</label>
      <select
        id="fv-outcome"
        className={select}
        value={query.outcome ?? "all"}
        onChange={(e) => onChange({ outcome: e.target.value === "all" ? undefined : e.target.value })}
      >
        {OUTCOME_FILTERS.map((o) => (
          <option key={o.id} value={o.id}>
            {o.label}
          </option>
        ))}
      </select>
    </div>
  );
}

function BoundaryStrip({ boundary }: { boundary: NonNullable<FieldViewData["boundary"]> }) {
  return (
    <div
      data-testid="boundary-dimensions"
      className="mt-3 rounded-lg border border-line bg-surface-2 px-3 py-2 text-xs"
    >
      <div className="flex flex-wrap items-center justify-between gap-1.5">
        <span className="font-semibold text-text">
          Boundary dimensions ({boundary.illustrative ? "illustrative" : "sourced"})
        </span>
        <span className="tabular text-muted">
          {boundary.straight_m} m straight · {boundary.behind_m} m behind · {boundary.off_square_m} m off ·{" "}
          {boundary.leg_square_m} m leg · {boundary.inner_ring_m} m ring · {boundary.pitch_length_m} m pitch
        </span>
      </div>
      {boundary.note && <p className="mt-0.5 text-[11px] text-faint">{boundary.note}</p>}
    </div>
  );
}

function Legend({ hand }: { hand: Hand }) {
  return (
    <div className="mt-3 space-y-2 border-t border-line pt-3">
      <ul className="flex flex-wrap gap-x-4 gap-y-1.5 text-xs font-medium text-muted" aria-label="Legend">
        {OUTCOMES.map((o) => (
          <li key={o.id} className="flex items-center gap-1.5">
            <MarkerIcon outcome={o.id} />
            {o.label}
          </li>
        ))}
      </ul>
      <p className="text-[11px] text-muted">
        Bowler’s end up. Dashed paths mark approximate placement.{" "}
        {hand === "left" ? "Left-hander: the field is mirrored." : hand === null ? "Left-handers' shots are mirrored." : ""}
      </p>
    </div>
  );
}

function useZoneName(view: FieldViewData, hand: Hand) {
  return useMemo(() => {
    const names = new Map(view.zones.map((z) => [z.id, hand === "left" ? z.name_left : z.name]));
    return (id: number) => names.get(id) ?? `Zone ${id}`;
  }, [view.zones, hand]);
}

function ZoneTable({ view, hand, onSelect }: { view: FieldViewData; hand: Hand; onSelect: (z: number) => void }) {
  const name = useZoneName(view, hand);
  const rows = [...view.zone_totals].filter((t) => t.balls > 0).sort((a, b) => b.runs - a.runs || a.zone - b.zone);
  const leaders = rows.filter((row) => row.runs > 0).slice(0, 3);
  const total = rows.reduce((sum, row) => sum + row.runs, 0);
  const leadingRuns = leaders.reduce((sum, row) => sum + row.runs, 0);
  const leadingBoundaries = leaders.reduce((sum, row) => sum + row.boundaries, 0);
  return (
    <Card className="rounded-xl shadow-none">
      <CardHeader title="Runs by zone" aside={<span className="text-xs text-muted">Share of placed runs</span>} />
      {rows.length === 0 ? (
        <p className="px-4 pb-4 text-sm text-muted">No placed balls for these filters.</p>
      ) : (
        <table className="w-full text-sm" data-testid="zone-table">
          <thead>
            <tr className="bg-surface-2 text-[11px] font-semibold text-muted uppercase">
              <th className="px-4 pb-2 text-left font-semibold">Zone</th>
              <th className="pb-2 text-right font-semibold">Runs</th>
              <th className="pb-2 text-right font-semibold">%</th>
              <th className="px-3 py-2 text-right font-semibold sm:px-4">Boundaries</th>
            </tr>
          </thead>
          <tbody className="tabular">
            {rows.map((t) => (
              <tr
                key={t.zone}
                className="cursor-pointer border-t border-line hover:bg-surface-2"
                onClick={() => onSelect(t.zone)}
              >
                <td className="px-4 py-2">
                  <button type="button" className="text-left font-semibold text-brand underline-offset-2 hover:underline">
                    {name(t.zone)}
                  </button>
                </td>
                <td className="py-2 text-right font-bold">{t.runs}</td>
                <td className="py-2 text-right text-muted">{t.runs_pct}%</td>
                <td className="px-3 py-2 text-right text-muted sm:px-4">{t.boundaries}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {leaders.length > 0 && (
        <p className="mx-4 my-3 border-l-2 border-brand pl-3 text-xs leading-relaxed text-muted">
          <strong className="tabular font-semibold text-text">{(100 * leadingRuns / total).toFixed(1)}% of placed runs</strong>
          {" "}came through {new Intl.ListFormat("en", { style: "long", type: "conjunction" }).format(leaders.map((row) => name(row.zone)))}.
          {" "}{leadingRuns} runs and {leadingBoundaries} {leadingBoundaries === 1 ? "boundary" : "boundaries"}.
        </p>
      )}
    </Card>
  );
}

function ZoneCard({
  view,
  zone,
  hand,
  onClose,
}: {
  view: FieldViewData;
  zone: number;
  hand: Hand;
  onClose: () => void;
}) {
  const name = useZoneName(view, hand);
  const total = view.zone_totals.find((t) => t.zone === zone);
  const balls = view.balls.filter((b) => b.ground_zone === zone);
  return (
    <Card className="rounded-xl shadow-none" data-testid="zone-card">
      <CardHeader
        title={name(zone)}
        aside={
          <button type="button" onClick={onClose} className="text-xs font-semibold text-muted hover:text-text">
            All zones
          </button>
        }
      />
      <p className="tabular px-4 text-sm text-muted">
        <span className="font-bold text-text">{total?.runs ?? 0}</span> runs ({total?.runs_pct ?? 0}%) ·{" "}
        {balls.length} balls · {total?.boundaries ?? 0} boundaries
      </p>
      <BallList balls={balls} compact />
    </Card>
  );
}

function BallList({ balls, compact = false }: { balls: FieldBall[]; compact?: boolean }) {
  if (balls.length === 0) return <p className="px-4 py-4 text-sm text-muted">No balls.</p>;
  return (
    <ul className={cn("mt-2 divide-y divide-line", compact && "max-h-96 overflow-y-auto")} data-testid="ball-list">
      {[...balls].reverse().map((b) => (
        <li key={b.seq} className="flex gap-3 px-4 py-2 text-sm">
          <span className="tabular w-9 shrink-0 text-xs font-bold text-muted">{b.label}</span>
          <div className="min-w-0 flex-1">
            <p className="flex flex-wrap items-center gap-x-1.5 font-medium">
              <MarkerIcon outcome={b.outcome} />
              {outcomeLabel(b)}
              <span className="font-normal text-muted">
                · {b.batter} b {b.bowler}
              </span>
            </p>
            <p className="text-xs text-faint">
              {b.zone_name ? `${b.zone_name}${b.approximate ? " (approx.)" : ""}` : "No position in commentary"}
            </p>
          </div>
        </li>
      ))}
    </ul>
  );
}
