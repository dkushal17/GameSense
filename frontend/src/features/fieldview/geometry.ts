import type { FieldBall } from "@/entities";

/**
 * Ground coordinates: the boundary is a circle of radius 1 around the pitch centre,
 * the bowler's end is up. Angles are degrees clockwise from straight (as the API sends).
 */
export const VIEW = 1.22; // half-size of the SVG viewBox: room for sixes beyond the rope
export const STRIKER = { x: 0, y: 0.09 }; // striker's crease, below the centre
export const PITCH = { width: 0.05, length: 0.2 };

export function point(angle: number, distance: number): { x: number; y: number } {
  const rad = (angle * Math.PI) / 180;
  return { x: round(Math.sin(rad) * distance), y: round(-Math.cos(rad) * distance) };
}

/** SVG path of a ground sector between two angles, from the centre to `radius`. */
export function wedge(start: number, end: number, radius = 1): string {
  const span = (end - start + 360) % 360 || 360;
  const a = point(start, radius);
  const b = point(start + span, radius);
  const large = span > 180 ? 1 : 0;
  return `M0 0L${a.x} ${a.y}A${radius} ${radius} 0 ${large} 1 ${b.x} ${b.y}Z`;
}

export function midAngle(start: number, end: number): number {
  const span = (end - start + 360) % 360 || 360;
  return (start + span / 2) % 360;
}

const round = (v: number) => Math.round(v * 10_000) / 10_000 || 0; // no -0

export type Outcome = FieldBall["outcome"];

export const OUTCOMES: { id: Outcome; label: string; color: string }[] = [
  { id: "dot", label: "Dot", color: "var(--shot-dot)" },
  { id: "runs", label: "1–3 runs", color: "var(--shot-runs)" },
  { id: "four", label: "Four", color: "var(--shot-four)" },
  { id: "six", label: "Six", color: "var(--shot-six)" },
  { id: "wicket", label: "Wicket", color: "var(--shot-wicket)" },
];

export const outcomeColor = (o: Outcome) => OUTCOMES.find((x) => x.id === o)!.color;
export const outcomeLabel = (b: Pick<FieldBall, "outcome" | "runs">) =>
  b.outcome === "runs" ? `${b.runs} run${b.runs === 1 ? "" : "s"}` : OUTCOMES.find((x) => x.id === b.outcome)!.label;

/** Zone shading: one hue, stronger with more runs (sequential, never a rainbow). */
export function zoneOpacity(runs: number, maxRuns: number): number {
  if (maxRuns <= 0 || runs <= 0) return 0;
  return round(0.05 + 0.3 * (runs / maxRuns));
}
