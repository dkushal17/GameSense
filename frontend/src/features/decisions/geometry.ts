/**
 * Ground coordinates as in Field View: radius 1 is the rope, the bowler's end is up,
 * angles are degrees clockwise from straight. Kept here so this feature stands alone.
 */
export const VIEW = 1.15;
export const STRIKER = { x: 0, y: 0.09 };

export function point(angle: number, distance: number): { x: number; y: number } {
  const rad = (angle * Math.PI) / 180;
  const r = (v: number) => Math.round(v * 10_000) / 10_000 || 0;
  return { x: r(Math.sin(rad) * distance), y: r(-Math.cos(rad) * distance) };
}

export function wedge(start: number, end: number, radius = 1): string {
  const span = (end - start + 360) % 360 || 360;
  const a = point(start, radius);
  const b = point(start + span, radius);
  return `M0 0L${a.x} ${a.y}A${radius} ${radius} 0 ${span > 180 ? 1 : 0} 1 ${b.x} ${b.y}Z`;
}

export function midAngle(start: number, end: number): number {
  const span = (end - start + 360) % 360 || 360;
  return (start + span / 2) % 360;
}
