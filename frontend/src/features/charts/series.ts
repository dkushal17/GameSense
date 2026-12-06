import type { Charts } from "@/entities";

/** One row per over with both innings side by side, as Recharts wants it. */
export interface OverRow {
  over: number;
  runs1: number | null;
  runs2: number | null;
  wkts1: number;
  wkts2: number;
  total1: number | null;
  total2: number | null;
  crr1: number | null;
  crr2: number | null;
  rrr2: number | null;
}

export function overRows(charts: Charts, totalOvers = 20): OverRow[] {
  const [first, second] = charts.innings;
  const lastOver = Math.max(
    totalOvers,
    ...charts.innings.flatMap((i) => i.points.map((p) => p.over)),
  );
  return Array.from({ length: lastOver }, (_, i) => {
    const over = i + 1;
    const a = first?.points.find((p) => p.over === over);
    const b = second?.points.find((p) => p.over === over);
    return {
      over,
      runs1: a?.runs ?? null,
      runs2: b?.runs ?? null,
      wkts1: a?.wickets ?? 0,
      wkts2: b?.wickets ?? 0,
      total1: a?.cumulative_runs ?? null,
      total2: b?.cumulative_runs ?? null,
      crr1: a?.run_rate ?? null,
      crr2: b?.run_rate ?? null,
      rrr2: b?.required_run_rate ?? null,
    };
  });
}

/** Worm needs a starting point at over 0 so lines begin at the origin. */
export function wormRows(rows: OverRow[], inningsCount: number): Array<Pick<OverRow, "over" | "total1" | "total2" | "wkts1" | "wkts2">> {
  const origin = { over: 0, total1: 0, total2: inningsCount > 1 ? 0 : null, wkts1: 0, wkts2: 0 };
  return [origin, ...rows];
}
