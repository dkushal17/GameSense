"use client";

import Link from "next/link";

import type { Decision, DecisionZone, Decisions } from "@/entities";
import { cn } from "@/shared/lib/cn";

import { STRIKER, VIEW, midAngle, point, wedge } from "./geometry";
import { cue, factor, sampleText } from "./model";

/** Where a fact comes from; inferences never carry "Observed". */
export function SourceTag({
  kind,
}: {
  kind: "observed" | "commentary" | "illustrative" | "historical" | "inference" | "estimate";
}) {
  const label = {
    observed: "Observed",
    commentary: "From commentary",
    illustrative: "Illustrative",
    historical: "Historical",
    inference: "Inference",
    estimate: "Model estimate",
  }[kind];
  return (
    <span
      data-testid="source-tag"
      data-kind={kind}
      className={cn(
        "inline-flex shrink-0 items-center rounded-full px-2 py-0.5 text-[10px] font-semibold tracking-wide uppercase",
        kind === "inference" || kind === "estimate" ? "border border-dashed border-line text-muted" : "bg-surface-2 text-muted",
        kind === "historical" && "bg-brand-soft text-text",
      )}
    >
      {label}
    </span>
  );
}

function Chips({ items }: { items: [string, string | null][] }) {
  const shown = items.filter(([, v]) => v);
  if (shown.length === 0) return null;
  return (
    <ul className="flex flex-wrap gap-1.5" data-testid="delivery-cues">
      {shown.map(([k, v]) => (
        <li key={k} className="rounded-full bg-surface-2 px-2 py-0.5 text-xs">
          <span className="text-muted">{k}</span> <span className="font-semibold">{v}</span>
        </li>
      ))}
    </ul>
  );
}

const GAP = /vacant|gap|unmanned|no one at|nobody at/i;

/** Batter: the shot into its zone, that side's rope distance, commentary-verified gaps, delivery cues. */
export function BatterVisual({
  decision,
  data,
  matchId,
  fieldLink = true,
}: {
  decision: Decision;
  data: Decisions;
  matchId: string;
  fieldLink?: boolean;
}) {
  const c = decision.context;
  const zone = data.zones.find((z) => z.id === c.zone_id);
  const gap = c.field_cue && GAP.test(c.field_cue) ? c.field_cue : null;
  return (
    <div className="space-y-3" data-testid="batter-visual">
      {zone ? (
        <MiniGround zones={data.zones} zone={zone} depth={c.zone_depth} gap={Boolean(gap)} label={c.zone_boundary_m ? `${c.zone_boundary_m} m` : null} />
      ) : (
        <p className="text-sm text-muted">Where the ball went is not in the commentary.</p>
      )}
      {zone && (
        <p className="flex flex-wrap items-center gap-1.5 text-sm">
          <span>
            Into <b>{zone.name}</b>
            {c.zone_depth && ` (${c.zone_depth === "inner" ? "inside the ring" : "outfield"})`}
            {c.zone_boundary_m !== null && (
              <>
                {" "}· rope about <b data-testid="boundary-m">{c.zone_boundary_m} m</b> {c.zone_boundary_side && `(${c.zone_boundary_side})`}
              </>
            )}
          </span>
          {data.boundary?.illustrative && <SourceTag kind="illustrative" />}
        </p>
      )}
      {zone && fieldLink && (
        <Link href={`/matches/${matchId}/field?ball=${decision.seq}`} className="inline-block text-sm font-semibold text-brand underline-offset-2 hover:underline" data-testid="field-link">
          See the shot on Field
        </Link>
      )}
      {gap && (
        <p className="flex items-start gap-1.5 text-sm" data-testid="verified-gap">
          <SourceTag kind="commentary" />
          <span>Gap mentioned: “{gap}”</span>
        </p>
      )}
      <DeliveryCues decision={decision} />
    </div>
  );
}

function DeliveryCues({ decision }: { decision: Decision }) {
  const c = decision.context;
  const items: [string, string | null][] = [
    ["Line", cue(c.line)],
    ["Length", cue(c.length)],
    ["Variation", cue(c.variation)],
    ["Angle", cue(c.angle)],
    ["Shot", cue(c.shot)],
  ];
  if (!items.some(([, v]) => v)) return null;
  return (
    <div className="space-y-1.5">
      <div className="flex items-center gap-1.5">
        <p className="text-[11px] font-semibold tracking-wide text-muted uppercase">The delivery</p>
        <SourceTag kind="commentary" />
      </div>
      <Chips items={items} />
    </div>
  );
}

function MiniGround({
  zones,
  zone,
  depth,
  gap,
  label,
}: {
  zones: DecisionZone[];
  zone: DecisionZone;
  depth: "inner" | "outer" | null;
  gap: boolean;
  label: string | null;
}) {
  const angle = midAngle(zone.start, zone.end);
  const end = point(angle, depth === "inner" ? 0.42 : 0.9);
  const tag = point(angle, 1.02);
  const length = Math.hypot(end.x - STRIKER.x, end.y - STRIKER.y);
  return (
    <svg
      viewBox={`${-VIEW} ${-VIEW} ${2 * VIEW} ${2 * VIEW}`}
      className="mx-auto block aspect-square w-full max-w-[240px]"
      role="img"
      aria-label={`Shot into ${zone.name}${label ? `, rope about ${label}` : ""}`}
      data-testid="mini-ground"
    >
      <circle r={1} fill="var(--field-turf)" />
      {zones.map((z) => (
        <path
          key={z.id}
          d={wedge(z.start, z.end)}
          fill="var(--brand)"
          fillOpacity={z.id === zone.id ? 0.28 : 0}
          stroke="var(--line)"
          strokeWidth={0.006}
          strokeDasharray={z.id === zone.id && gap ? "0.03 0.02" : undefined}
          data-zone={z.id}
          data-active={z.id === zone.id || undefined}
        />
      ))}
      <circle r={0.5} fill="none" stroke="var(--line)" strokeWidth={0.008} strokeDasharray="0.03 0.03" />
      <rect x={-0.025} y={-0.1} width={0.05} height={0.2} fill="var(--pitch)" />
      <line
        x1={STRIKER.x}
        y1={STRIKER.y}
        x2={end.x}
        y2={end.y}
        stroke="var(--text)"
        strokeWidth={0.02}
        strokeLinecap="round"
        strokeDasharray={length}
        className="animate-[draw-shot_700ms_ease-out_both] motion-reduce:animate-none"
        style={{ ["--shot-length" as string]: length }}
        data-testid="shot-line"
      />
      <circle cx={end.x} cy={end.y} r={0.035} fill="var(--text)" />
      {label && (
        <text x={tag.x} y={tag.y} fontSize={0.09} textAnchor="middle" dominantBaseline="middle" fill="var(--text)" fontWeight={700}>
          {label}
        </text>
      )}
    </svg>
  );
}

// Far end first, as on a pitch map seen from behind the bowler: short at the top,
// yorker at the batter's feet; columns run off side to leg side (batter-relative).
const LENGTHS = ["short_bouncer", "back_of_length", "good_length", "full", "full_toss", "yorker"] as const;
const LINES = ["outside_off", "off_stump", "middle_stump", "leg_stump", "down_leg"] as const;
const LENGTH_LABEL: Record<(typeof LENGTHS)[number], string> = {
  short_bouncer: "Short",
  back_of_length: "Back of length",
  good_length: "Good length",
  full: "Full",
  full_toss: "Full toss",
  yorker: "Yorker",
};
const LINE_LABEL: Record<(typeof LINES)[number], string> = {
  outside_off: "Wide off",
  off_stump: "Off",
  middle_stump: "Middle",
  leg_stump: "Leg",
  down_leg: "Down leg",
};

/** Bowler: line and length (commentary words, not tracking), batter profile, history. */
export function BowlerVisual({ decision }: { decision: Decision }) {
  const c = decision.context;
  const profile = factor(decision.factors, "batter_matchup_and_profile");
  const record = factor(decision.factors, "bowler_effectiveness");
  return (
    <div className="space-y-3" data-testid="bowler-visual">
      {c.line || c.length ? (
        <div>
          <div className="mb-1.5 flex items-center gap-1.5">
            <p className="text-[11px] font-semibold tracking-wide text-muted uppercase">Line and length</p>
            <SourceTag kind="commentary" />
          </div>
<PitchMap line={c.line} length={c.length} />
        </div>
      ) : (
        <p className="text-sm text-muted">The commentary does not describe this ball&apos;s line or length.</p>
      )}
      <DeliveryCues decision={decision} />
      {profile && <FactorLine title={`${c.striker_name ?? "Batter"}: strengths and weaknesses`} f={profile} />}
      {record && <FactorLine title={`${c.bowler_name ?? "Bowler"}: record in this phase`} f={record} />}
    </div>
  );
}

export function PitchMap({ line, length }: { line: string | null; length: string | null }) {
  const label = [length && LENGTH_LABEL[length as (typeof LENGTHS)[number]], line && LINE_LABEL[line as (typeof LINES)[number]]]
    .filter(Boolean)
    .join(", ");
  return (
    <div role="img" aria-label={`Pitch map: ${label || "not described"}`} data-testid="pitch-map">
      <div className="grid grid-cols-[5.5rem_repeat(5,minmax(0,1fr))] gap-0.5 text-[10px]">
        <span />
        {LINES.map((l) => (
          <span key={l} className={cn("truncate text-center", l === line ? "font-bold text-text" : "text-faint")} data-line={l}>
            {LINE_LABEL[l]}
          </span>
        ))}
        {LENGTHS.map((len) => (
          <div key={len} className="contents">
            <span className={cn("truncate pr-1 text-right", len === length ? "font-bold text-text" : "text-faint")}>
              {LENGTH_LABEL[len]}
            </span>
            {LINES.map((l) => {
              const hit = len === length && l === line;
              const lane = (len === length && !line) || (l === line && !length);
              const cross = len === length || l === line;
              return (
                <span
                  key={l}
                  data-active={hit || lane || undefined}
                  className={cn(
                    "h-4 rounded-sm",
                    hit || lane ? "bg-text" : cross ? "bg-(--pitch)" : "bg-(--pitch)/35",
                  )}
                  title={`${LENGTH_LABEL[len]}, ${LINE_LABEL[l]}`}
                />
              );
            })}
          </div>
        ))}
      </div>
      <p className="mt-1 text-[10px] text-faint">Off side ← → leg side · words from the commentary, not ball tracking</p>
    </div>
  );
}

/** Captain: who was chosen, the phase and quota, the matchup, field mentions. */
export function CaptainVisual({ decision }: { decision: Decision }) {
  const c = decision.context;
  const used = oversToBalls(c.bowler_overs_before);
  const quota = c.bowler_quota_overs * 6;
  const matchup = factor(decision.factors, "batter_matchup_and_profile");
  const toss = decision.kind === "toss_decision";
  return (
    <div className="space-y-3" data-testid="captain-visual">
      {!toss && c.bowler_name && (
        <div className="rounded-xl bg-surface-2 p-3">
          <p className="text-[11px] font-semibold tracking-wide text-muted uppercase">Bowler chosen</p>
          <p className="font-bold">{c.bowler_name}</p>
          <p className="text-xs text-muted">
            {c.bowler_style ?? "Style unknown"} · {c.bowler_type === "unknown" ? "type unknown" : c.bowler_type}
          </p>
          <div className="mt-2" data-testid="quota">
            <div className="flex justify-between text-xs">
              <span>Overs bowled before this one</span>
              <span className="tabular font-semibold">
                {c.bowler_overs_before} of {c.bowler_quota_overs}
              </span>
            </div>
            <div className="mt-1 h-2 overflow-hidden rounded-full bg-surface-3">
              <div
                className="h-full rounded-full bg-brand transition-[width] duration-700 motion-reduce:transition-none"
                style={{ width: `${Math.min(100, (100 * used) / quota)}%` }}
              />
            </div>
          </div>
        </div>
      )}
      <Chips
        items={[
          ["Phase", toss ? "before the match" : c.phase],
          ["Score", toss ? null : `${c.score} (${c.overs} ov)`],
          ["Facing", toss ? null : c.striker_name],
          ["Target", c.target ? String(c.target) : null],
        ]}
      />
      {!toss && matchup && <FactorLine title="Matchup" f={matchup} />}
      {c.field_cue && (
        <p className="flex items-start gap-1.5 text-sm" data-testid="field-mention">
          <SourceTag kind="commentary" />
          <span>Field: “{c.field_cue}”</span>
        </p>
      )}
    </div>
  );
}

export function oversToBalls(overs: string): number {
  const [o, b] = overs.split(".").map(Number);
  return (o ?? 0) * 6 + (b ?? 0);
}

function FactorLine({ title, f }: { title: string; f: NonNullable<ReturnType<typeof factor>> }) {
  const n = sampleText(f);
  return (
    <div className="rounded-xl border border-line p-3 text-sm">
      <div className="mb-1 flex flex-wrap items-center gap-1.5">
        <p className="font-semibold">{title}</p>
        {f.is_historical && <SourceTag kind="historical" />}
        {n && <span className="tabular text-[11px] text-muted">{n}</span>}
      </div>
      <p className="text-muted">{f.summary}</p>
    </div>
  );
}
