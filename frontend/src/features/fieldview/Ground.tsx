"use client";

import { useState } from "react";

import type { FieldBall, FieldView } from "@/entities";
import { cn } from "@/shared/lib/cn";

import {
  type Outcome,
  PITCH,
  STRIKER,
  VIEW,
  midAngle,
  outcomeColor,
  outcomeLabel,
  point,
  wedge,
  zoneOpacity,
} from "./geometry";

export type Hand = "left" | "right" | null;

interface GroundProps {
  view: FieldView;
  hand: Hand;
  highlight: number | null;
  newest: number | null;
  selectedZone: number | null;
  onSelectZone: (zone: number | null) => void;
  /** Small, read-only ground (the per-ball pop-up): no labels, taps or tooltips. */
  compact?: boolean;
}

/** Top-down ground: zone shading, 30-yard circle, pitch and one line per placed ball (B7). */
export function Ground({
  view,
  hand,
  highlight,
  newest,
  selectedZone,
  onSelectZone,
  compact = false,
}: GroundProps) {
  const [hover, setHover] = useState<FieldBall | null>(null);
  const totals = new Map(view.zone_totals.map((t) => [t.zone, t]));
  const maxRuns = Math.max(0, ...view.zone_totals.map((t) => t.runs));
  const placed = view.balls.filter((b) => b.placed && b.angle !== null && b.distance !== null);
  // Compact view: a wicket with no named position (bowled, lbw) is marked at the stumps.
  const stumped = compact ? view.balls.filter((b) => !b.placed && b.outcome === "wicket") : [];
  // Draw dots first and the highlighted ball last so it sits on top.
  const ordered = [...placed].sort(
    (a, b) => rank(a, highlight) - rank(b, highlight) || a.seq - b.seq,
  );
  const zoneName = (id: number) => {
    const z = view.zones.find((x) => x.id === id)!;
    return hand === "left" ? z.name_left : z.name;
  };

  return (
    <div className="relative mx-auto aspect-square w-full max-w-[560px]">
      <svg
        viewBox={`${-VIEW} ${-VIEW} ${2 * VIEW} ${2 * VIEW}`}
        className={cn("h-full w-full select-none", compact && "pointer-events-none")}
        role="img"
        aria-label={`Field View: ${placed.length} placed balls. Zones shaded by runs.`}
        data-testid="ground"
      >
        <circle r={1} fill="var(--field-turf)" />
        {view.zones.map((z) => {
          const t = totals.get(z.id);
          const selected = selectedZone === z.id;
          return (
            <path
              key={z.id}
              d={wedge(z.start, z.end)}
              fill="var(--brand)"
              fillOpacity={compact && selected ? 0.22 : zoneOpacity(t?.runs ?? 0, maxRuns)}
              stroke={selected ? "var(--brand)" : "var(--line)"}
              strokeWidth={selected ? 0.014 : 0.004}
              className="cursor-pointer transition-[fill-opacity] hover:fill-opacity-60"
              onClick={() => onSelectZone(selected ? null : z.id)}
              data-testid="zone"
              data-zone={z.id}
            >
              <title>{`${zoneName(z.id)}: ${t?.runs ?? 0} runs (${t?.runs_pct ?? 0}%)`}</title>
            </path>
          );
        })}
        <circle r={1} fill="none" stroke="var(--muted)" strokeWidth={compact ? 0.02 : 0.01} />
        <circle
          r={view.inner_ring}
          fill="none"
          stroke="var(--faint)"
          strokeWidth={0.006}
          strokeDasharray="0.025 0.02"
          pointerEvents="none"
        />
        <rect
          x={-PITCH.width / 2}
          y={-PITCH.length / 2}
          width={PITCH.width}
          height={PITCH.length}
          rx={0.006}
          fill="var(--pitch)"
          pointerEvents="none"
        />
        <g className={cn("max-sm:hidden", compact && "hidden")} pointerEvents="none">
          {view.zones.map((z) => {
            const p = point(midAngle(z.start, z.end), 0.8);
            return (
              <text
                key={z.id}
                x={p.x}
                y={p.y}
                textAnchor="middle"
                dominantBaseline="middle"
                fontSize={0.045}
                fontWeight={600}
                fill="var(--faint)"
              >
                {zoneName(z.id)}
              </text>
            );
          })}
        </g>
        {hand && !compact && <SideLabels hand={hand} />}
        {!compact && view.boundary && (
          <BoundaryLabels
            boundary={view.boundary}
            innerRing={view.inner_ring}
            hand={hand}
          />
        )}
        {ordered.map((b) => (
          <Shot
            key={b.seq}
            ball={b}
            dim={highlight !== null && highlight !== b.seq}
            lift={highlight === b.seq}
            animate={newest === b.seq}
            scale={compact ? 2 : 1}
            onHover={setHover}
          />
        ))}
        <circle cx={STRIKER.x} cy={STRIKER.y} r={0.014} fill="var(--text)" pointerEvents="none" />
        {stumped.map((b) => (
          <g key={b.seq} className="animate-shot-in" style={{ transformBox: "view-box", transformOrigin: `${STRIKER.x}px ${STRIKER.y}px` }} data-testid="stumps-wicket" data-seq={b.seq}>
            <Marker outcome="wicket" x={STRIKER.x} y={STRIKER.y} color={outcomeColor("wicket")} size={0.09} />
          </g>
        ))}
      </svg>
      {hand && <HandTag hand={hand} compact={compact} />}
      {hover && <Tip ball={hover} zone={hover.zone_name} />}
    </div>
  );
}

/** Which batter the ground is drawn for: left-handers' fields are mirrored. */
function HandTag({ hand, compact }: { hand: "left" | "right"; compact: boolean }) {
  const left = hand === "left";
  return (
    <span
      className={cn(
        "absolute top-0 left-0 rounded-full border px-2 py-0.5 font-bold tracking-wide",
        compact ? "text-[10px]" : "text-xs",
        left ? "border-brand/40 bg-brand/10 text-brand" : "border-line bg-surface-2 text-muted",
      )}
      title={left ? "Left-handed batter: the field is mirrored" : "Right-handed batter"}
      data-testid="hand-tag"
    >
      {left ? "LHB" : "RHB"}
    </span>
  );
}

function rank(b: FieldBall, highlight: number | null): number {
  if (b.seq === highlight) return 3;
  return b.outcome === "dot" ? 0 : 1;
}

function SideLabels({ hand }: { hand: "left" | "right" }) {
  const off = hand === "right" ? 1 : -1;
  return (
    <g fontSize={0.06} fontWeight={800} fill="var(--muted)" letterSpacing={0.01} pointerEvents="none">
      <text x={off * 1.08} y={-1.1} textAnchor="middle">OFF</text>
      <text x={-off * 1.08} y={-1.1} textAnchor="middle">LEG</text>
    </g>
  );
}

function BoundaryLabels({
  boundary,
  innerRing,
  hand,
}: {
  boundary: NonNullable<FieldView["boundary"]>;
  innerRing: number;
  hand: Hand;
}) {
  const rightSquare = hand === "left" ? boundary.leg_square_m : boundary.off_square_m;
  const leftSquare = hand === "left" ? boundary.off_square_m : boundary.leg_square_m;
  return (
    <g
      fontSize={0.044}
      fontWeight={700}
      fill="var(--muted)"
      pointerEvents="none"
      data-testid="boundary-dimensions-svg"
    >
      <text x={0} y={-1.06} textAnchor="middle">
        {boundary.straight_m}m straight
      </text>
      <text x={0} y={1.1} textAnchor="middle">
        {boundary.behind_m}m behind
      </text>
      <text x={1.06} y={0.02} textAnchor="start">
        {rightSquare}m
      </text>
      <text x={-1.06} y={0.02} textAnchor="end">
        {leftSquare}m
      </text>
      <text x={0} y={innerRing + 0.055} textAnchor="middle" fontSize={0.036} fill="var(--faint)">
        {boundary.inner_ring_m}m (30 yd) ring
      </text>
      <text x={0.08} y={0} textAnchor="start" fontSize={0.034} fill="var(--faint)">
        {boundary.pitch_length_m}m pitch
      </text>
    </g>
  );
}

function Shot({
  ball,
  dim,
  lift,
  animate,
  scale,
  onHover,
}: {
  ball: FieldBall;
  dim: boolean;
  lift: boolean;
  animate: boolean;
  /** Thicker lines and markers on the small pop-up ground. */
  scale: number;
  onHover: (b: FieldBall | null) => void;
}) {
  const end = point(ball.angle!, ball.distance!);
  const color = outcomeColor(ball.outcome);
  const boundary = ball.outcome === "four" || ball.outcome === "six";
  return (
    <g
      opacity={dim ? 0.2 : ball.outcome === "dot" ? 0.75 : 1}
      className={cn(animate && "animate-shot-in")}
      style={{ transformBox: "view-box", transformOrigin: `${STRIKER.x}px ${STRIKER.y}px` }}
      data-testid="shot"
      data-seq={ball.seq}
      data-outcome={ball.outcome}
      data-approximate={ball.approximate || undefined}
    >
      <line
        x1={STRIKER.x}
        y1={STRIKER.y}
        x2={end.x}
        y2={end.y}
        stroke={color}
        strokeWidth={(lift ? 0.016 : boundary ? 0.011 : 0.008) * scale}
        strokeLinecap="round"
        strokeDasharray={ball.approximate ? `${0.035 * scale} ${0.018 * scale}` : undefined}
      />
      <Marker outcome={ball.outcome} x={end.x} y={end.y} color={color} size={(lift ? 0.042 : 0.03) * scale} />
      <circle
        cx={end.x}
        cy={end.y}
        r={0.06}
        fill="transparent"
        className="cursor-pointer"
        onMouseEnter={() => onHover(ball)}
        onMouseLeave={() => onHover(null)}
        onClick={() => onHover(ball)}
      />
    </g>
  );
}

/** Each outcome has its own shape, so colour is never the only signal (PRD NFR). */
export function Marker({
  outcome,
  x,
  y,
  color,
  size,
}: {
  outcome: Outcome;
  x: number;
  y: number;
  color: string;
  size: number;
}) {
  const ring = { stroke: "var(--surface)", strokeWidth: size * 0.3 };
  switch (outcome) {
    case "dot":
      return <circle cx={x} cy={y} r={size * 0.6} fill="var(--surface)" stroke={color} strokeWidth={size * 0.35} />;
    case "runs":
      return <circle cx={x} cy={y} r={size * 0.75} fill={color} {...ring} />;
    case "four":
      return <rect x={x - size * 0.7} y={y - size * 0.7} width={size * 1.4} height={size * 1.4} rx={size * 0.2} fill={color} {...ring} />;
    case "six":
      return (
        <path
          d={`M${x} ${y - size}L${x + size} ${y}L${x} ${y + size}L${x - size} ${y}Z`}
          fill={color}
          {...ring}
        />
      );
    case "wicket":
      return (
        <path
          d={`M${x - size * 0.7} ${y - size * 0.7}L${x + size * 0.7} ${y + size * 0.7}M${x + size * 0.7} ${y - size * 0.7}L${x - size * 0.7} ${y + size * 0.7}`}
          stroke={color}
          strokeWidth={size * 0.45}
          strokeLinecap="round"
        />
      );
  }
}

function Tip({ ball, zone }: { ball: FieldBall; zone: string | null }) {
  const end = point(ball.angle!, ball.distance!);
  const left = ((end.x + VIEW) / (2 * VIEW)) * 100;
  const top = ((end.y + VIEW) / (2 * VIEW)) * 100;
  return (
    <div
      role="tooltip"
      className="pointer-events-none absolute z-10 w-60 max-w-full rounded-lg border border-line bg-surface p-2.5 text-xs shadow-card"
      style={{
        left: `clamp(0px, calc(${left}% - 7.5rem), max(0px, calc(100% - 15rem)))`,
        top: `${top}%`,
        transform: `translateY(${top > 50 ? "calc(-100% - 12px)" : "12px"})`,
      }}
      data-testid="shot-tip"
    >
      <p className="flex items-baseline justify-between gap-2 font-bold">
        <span>
          <span className="tabular text-faint">{ball.label}</span> {ball.batter}
        </span>
        <span className="flex items-center gap-1 text-muted">
          <MarkerIcon outcome={ball.outcome} />
          {outcomeLabel(ball)}
        </span>
      </p>
      <p className="text-faint">
        b {ball.bowler}
        {zone ? ` · ${zone}` : ""}
        {ball.approximate ? " (approx.)" : ""}
      </p>
      <p className="mt-1 text-muted">{ball.text}</p>
    </div>
  );
}

/** A legend-sized marker (text stays in text colours; the shape carries the colour). */
export function MarkerIcon({ outcome }: { outcome: Outcome }) {
  return (
    <svg viewBox="-0.06 -0.06 0.12 0.12" className="size-3 shrink-0" aria-hidden>
      <Marker outcome={outcome} x={0} y={0} color={outcomeColor(outcome)} size={0.04} />
    </svg>
  );
}
