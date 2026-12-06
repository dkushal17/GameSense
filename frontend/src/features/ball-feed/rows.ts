import type { Ball, OverEnd } from "@/entities";

export type FeedFilter = "all" | "boundaries" | "wickets";

export type FeedRow =
  | { kind: "innings"; key: string; inningsNo: number }
  | { kind: "over"; key: string; inningsNo: number; over: OverEnd }
  | { kind: "ball"; key: string; ball: Ball };

function keep(ball: Ball, filter: FeedFilter): boolean {
  if (filter === "boundaries") return ball.is_four || ball.is_six;
  if (filter === "wickets") return ball.is_wicket;
  return true;
}

/**
 * Newest-first feed rows. An over's summary sits above that over's balls, and an
 * innings header above each innings. Filters hide balls but keep the structure.
 */
export function buildFeedRows(balls: Ball[], filter: FeedFilter = "all"): FeedRow[] {
  const rows: FeedRow[] = [];
  let currentInnings = 0;
  for (const ball of balls) {
    if (ball.innings_no !== currentInnings) {
      currentInnings = ball.innings_no;
      rows.push({ kind: "innings", key: `inn-${ball.innings_no}`, inningsNo: ball.innings_no });
    }
    if (keep(ball, filter)) rows.push({ kind: "ball", key: `ball-${ball.seq}`, ball });
    if (ball.end_of_over && filter === "all") {
      rows.push({
        kind: "over",
        key: `over-${ball.innings_no}-${ball.end_of_over.over}`,
        inningsNo: ball.innings_no,
        over: ball.end_of_over,
      });
    }
  }
  return rows.reverse();
}
