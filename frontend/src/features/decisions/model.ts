import type { DecisionBrief, DecisionFactor, DecisionRole } from "@/entities";

export const ROLE_LABEL: Record<DecisionRole, string> = { batter: "Batter", bowler: "Bowler", captain: "Captain" };
export const ROLE_ORDER: DecisionRole[] = ["captain", "batter", "bowler"];

// Within a ball: the captain's real choices first, then the batter and bowler; a field
// mention (a commentary word, not a verified placement) last.
const LAST_KINDS = new Set(["field_placement_mention"]);

export function rank(d: Pick<DecisionBrief, "role" | "kind">): number {
  return (LAST_KINDS.has(d.kind) ? 10 : 0) + ROLE_ORDER.indexOf(d.role);
}

export const STANCE: Record<DecisionFactor["stance"], { label: string; tone: string }> = {
  supports_decision: { label: "Supports", tone: "bg-brand-soft text-text" },
  opposes_decision: { label: "Opposes", tone: "bg-wicket/12 text-text" },
  neutral_context: { label: "Context", tone: "bg-surface-2 text-muted" },
  insufficient_evidence: { label: "Not enough data", tone: "bg-extra/15 text-text" },
};

export interface BallDecisions {
  seq: number;
  innings_no: number;
  ball_label: string;
  items: DecisionBrief[];
}

/** The index grouped per ball, newest first; roles in a fixed order within a ball. */
export function byBall(index: DecisionBrief[], role: DecisionRole | "all" = "all"): BallDecisions[] {
  const groups = new Map<number, BallDecisions>();
  for (const d of index) {
    if (role !== "all" && d.role !== role) continue;
    const g = groups.get(d.seq) ?? { seq: d.seq, innings_no: d.innings_no, ball_label: d.ball_label, items: [] };
    g.items.push(d);
    groups.set(d.seq, g);
  }
  for (const g of groups.values()) g.items.sort((a, b) => rank(a) - rank(b));
  return [...groups.values()].sort((a, b) => b.seq - a.seq);
}

export function ballName(g: Pick<BallDecisions, "seq" | "innings_no" | "ball_label">): string {
  return g.seq === 0 ? "Toss" : `Inns ${g.innings_no} · ${g.ball_label}`;
}

/** Commentary cue names such as `back_of_length` read as words. */
export function cue(name: string | null | undefined): string | null {
  return name ? name.replaceAll("_", " ") : null;
}

/** Factors to show for a role first; the rest stay under "Show evidence". */
export function factor(factors: DecisionFactor[], key: string): DecisionFactor | undefined {
  return factors.find((f) => f.key === key);
}

export function sampleText(f: DecisionFactor): string | null {
  if (!f.is_historical) return null;
  if (f.sample_size === null) return "no sample";
  const unit = (f.sample_unit ?? "").replaceAll("_", " ");
  const ok = f.min_sample_required === null || f.sample_size >= f.min_sample_required;
  return `n = ${f.sample_size}${unit ? ` ${unit}` : ""}${ok ? "" : ` · below ${f.min_sample_required}`}`;
}
