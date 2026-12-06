import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Decision, DecisionBrief, DecisionFactor, Decisions } from "@/entities";
import { BallDecisionsCard, DecisionSheet } from "@/features/decisions";
import { DecisionDetail } from "@/features/decisions/DecisionSheet";
import { ballName, byBall, cue, sampleText } from "@/features/decisions/model";
import { oversToBalls } from "@/features/decisions/Visuals";
import type { RestClient } from "@/shared/api/rest";
import { initialMatchState, useMatchStore } from "@/stores/matchStore";

beforeEach(() => useMatchStore.setState(initialMatchState));
afterEach(cleanup);

function brief(seq: number, role: DecisionBrief["role"], kind = "shot_selection", o: Partial<DecisionBrief> = {}): DecisionBrief {
  return {
    decision_id: `${seq}:${role}:${kind}`, seq, innings_no: 1, ball_label: `0.${seq}`, role, kind,
    actor_id: "p1", actor_name: "A Batter", title: `${role} decision on ${seq}`, ...o,
  };
}

function f(key: string, o: Partial<DecisionFactor> = {}): DecisionFactor {
  return {
    key, label: key, stance: "neutral_context", is_historical: false, sample_size: null, sample_unit: null,
    min_sample_required: null, data_source: "ground_config", summary: `${key} summary`, ...o,
  };
}

function decision(o: Partial<Decision> = {}, ctx: Partial<Decision["context"]> = {}): Decision {
  return {
    decision_id: "3:batter:shot_selection", seq: 3, innings_no: 1, over_no: 0, ball_label: "0.3", role: "batter",
    kind: "shot_selection", actor_id: "p1", actor_name: "B Sai Sudharsan", title: "B Sai Sudharsan played 'flick'",
    concise_summary: "s", what_decision: "w", pre_decision_situation: "Before the ball at 0.2 overs, score was 0/0.",
    supporting_factors: ["Fine leg was open in the powerplay."], historical_evidence: ["Strong v pace (n = 400 balls)."],
    trade_offs: ["Risk of a leading edge."], immediate_observed_outcome: "FOUR via Fine leg, outer.",
    outcome_quality_note: "A successful outcome does not automatically mean a sound pre-decision choice.",
    narrator_mode: "deterministic_template", verified_intent_statement: null, insufficient_data_notes: ["Dew: unavailable."],
    factors: [
      f("boundary_dimensions"),
      f("batter_matchup_and_profile", { is_historical: true, sample_size: 412, sample_unit: "balls_faced", min_sample_required: 30, stance: "supports_decision" }),
      f("bowler_effectiveness", { is_historical: true, sample_size: 12, sample_unit: "legal_balls", min_sample_required: 30, stance: "insufficient_evidence" }),
    ],
    context: {
      phase: "powerplay", score: "8/0", overs: "0.2", target: null, current_run_rate: 24, required_run_rate: null,
      pressure_pi: 20, pressure_band: "Low", striker_id: "p1", striker_name: "B Sai Sudharsan", bowler_id: "b1",
      bowler_name: "JA Duffy", bowler_type: "pace", bowler_style: "Right-arm fast-medium", bowler_overs_before: "1.3",
      bowler_quota_overs: 4, zone_id: 2, zone_name: "Fine leg", zone_depth: "outer", zone_boundary_m: 71,
      zone_boundary_side: "square leg side", field_cue: "to the vacant deep fine leg fence", line: "leg_stump",
      length: "good_length", variation: null, angle: null, shot: "flick", ...ctx,
    },
    evidence: ["Commentary: 'flicked fine'"],
    ...o,
  };
}

function data(o: Partial<Decisions> = {}): Decisions {
  return {
    match_id: "m1", last_seq: 3, config_version: "decision_explainer_v1", min_historical_sample: 30,
    boundary: { straight_m: 75, behind_m: 68, off_square_m: 71, leg_square_m: 71, illustrative: true, note: "Typical" },
    zones: [
      { id: 1, name: "Straight", start: 340, end: 20 },
      { id: 2, name: "Fine leg", start: 20, end: 200 },
      { id: 3, name: "Cover", start: 200, end: 340 },
    ],
    index: [brief(0, "captain", "toss_decision"), brief(1, "bowler", "line_length_change"), brief(3, "batter"), brief(3, "captain", "bowling_change")],
    ball: null, decisions: [], ...o,
  };
}

const client = (getDecisions: RestClient["getDecisions"]) => ({ getDecisions }) as unknown as RestClient;

describe("decision model", () => {
  it("groups per ball, newest first, captain's choices, batter, bowler, field mentions last", () => {
    const g = byBall(data().index);
    expect(g.map((x) => x.seq)).toEqual([3, 1, 0]);
    expect(g[0]!.items.map((d) => d.role)).toEqual(["captain", "batter"]);
    expect(byBall(data().index, "bowler").map((x) => x.seq)).toEqual([1]);
    const mixed = byBall([brief(5, "captain", "field_placement_mention"), brief(5, "bowler", "yorker_usage"), brief(5, "batter")]);
    expect(mixed[0]!.items.map((d) => d.kind)).toEqual(["shot_selection", "yorker_usage", "field_placement_mention"]);
  });

  it("names balls, cues and samples", () => {
    expect(ballName({ seq: 0, innings_no: 1, ball_label: "0.0" })).toBe("Toss");
    expect(ballName({ seq: 140, innings_no: 2, ball_label: "2.4" })).toBe("Inns 2 · 2.4");
    expect(cue("back_of_length")).toBe("back of length");
    expect(sampleText(f("x", { is_historical: true, sample_size: 12, sample_unit: "legal_balls", min_sample_required: 30 }))).toBe(
      "n = 12 legal balls · below 30",
    );
    expect(sampleText(f("x"))).toBeNull();
    expect(oversToBalls("1.3")).toBe(9);
  });
});

describe("DecisionDetail", () => {
  it("keeps observations, inferences, history and the outcome apart", () => {
    render(<DecisionDetail decision={decision()} data={data()} matchId="m1" />);
    const tag = (id: string) => within(screen.getByTestId(id)).getByTestId("source-tag").dataset.kind;
    expect(tag("decision-situation")).toBe("observed");
    expect(tag("decision-why")).toBe("inference");
    expect(tag("decision-history")).toBe("historical");
    expect(tag("decision-outcome")).toBe("observed");
    expect(screen.getByTestId("decision-outcome").textContent).toContain("does not automatically mean");
    expect(screen.getByTestId("decision-why").textContent).toContain("not the player's own reason");
  });

  it("batter: the shot into its zone, the rope (illustrative), the gap and the delivery", () => {
    render(<DecisionDetail decision={decision()} data={data()} matchId="m1" />);
    const ground = screen.getByTestId("mini-ground");
    expect(ground.querySelector("[data-active]")?.getAttribute("data-zone")).toBe("2");
    expect(screen.getByTestId("shot-line")).toBeTruthy();
    expect(screen.getByTestId("boundary-m").textContent).toBe("71 m");
    expect(screen.getByTestId("batter-visual").querySelector('[data-kind="illustrative"]')).toBeTruthy();
    expect(screen.getByTestId("verified-gap").textContent).toContain("vacant deep fine leg");
    expect(screen.getByTestId("delivery-cues").textContent).toContain("good length");
    expect(screen.getByTestId("field-link").getAttribute("href")).toBe("/matches/m1/field?ball=3");
  });

  it("batter without a placed ball or a gap says so", () => {
    render(<DecisionDetail decision={decision({}, { zone_id: null, zone_name: null, field_cue: "slip in place" })} data={data()} matchId="m1" />);
    expect(screen.getByText("Where the ball went is not in the commentary.")).toBeTruthy();
    expect(screen.queryByTestId("verified-gap")).toBeNull();
  });

  it("bowler: line and length bands from commentary, profile and record with samples", () => {
    render(<DecisionDetail decision={decision({ role: "bowler", kind: "line_length_change" })} data={data()} matchId="m1" />);
    const map = screen.getByTestId("pitch-map");
    expect([...map.querySelectorAll("[data-active]")].map((e) => e.getAttribute("title"))).toEqual(["Good length, Leg"]);
    expect(map.getAttribute("aria-label")).toBe("Pitch map: Good length, Leg");
    expect(screen.getByTestId("bowler-visual").textContent).toContain("n = 412 balls faced");
    expect(screen.getByTestId("bowler-visual").textContent).toContain("below 30");
  });

  it("bowler with only a length marks the whole row", () => {
    render(<DecisionDetail decision={decision({ role: "bowler" }, { line: null, length: "yorker" })} data={data()} matchId="m1" />);
    const cells = [...screen.getByTestId("pitch-map").querySelectorAll("[data-active]")];
    expect(cells).toHaveLength(5);
    expect(cells.every((c) => c.getAttribute("title")?.startsWith("Yorker"))).toBe(true);
  });

  it("bowler without line or length", () => {
    render(<DecisionDetail decision={decision({ role: "bowler" }, { line: null, length: null })} data={data()} matchId="m1" />);
    expect(screen.getByText(/does not describe this ball/)).toBeTruthy();
  });

  it("captain: the bowler chosen, quota used, phase and field mention", () => {
    render(<DecisionDetail decision={decision({ role: "captain", kind: "bowling_change" })} data={data()} matchId="m1" />);
    const quota = screen.getByTestId("quota");
    expect(quota.textContent).toContain("1.3 of 4");
    expect((quota.querySelector("[style]") as HTMLElement).style.width).toBe("37.5%");
    expect(screen.getByTestId("captain-visual").textContent).toContain("powerplay");
    expect(screen.getByTestId("field-mention")).toBeTruthy();
  });

  it("toss: no bowler, phase before the match", () => {
    render(<DecisionDetail decision={decision({ role: "captain", kind: "toss_decision", seq: 0 })} data={data()} matchId="m1" />);
    expect(screen.queryByTestId("quota")).toBeNull();
    expect(screen.getByTestId("captain-visual").textContent).toContain("before the match");
  });

  it("expands the evidence behind the explanation", () => {
    render(<DecisionDetail decision={decision()} data={data()} matchId="m1" />);
    expect(screen.queryByTestId("evidence")).toBeNull();
    fireEvent.click(screen.getByTestId("evidence-toggle"));
    const rows = screen.getAllByTestId("factor");
    expect(rows.map((r) => r.dataset.stance)).toEqual(["neutral_context", "supports_decision", "insufficient_evidence"]);
    expect(screen.getByTestId("evidence").textContent).toContain("Dew: unavailable.");
    expect(screen.getByTestId("evidence").textContent).toContain("flicked fine");
  });
});

describe("sheet and Field card", () => {
  it("the Field card goes when a rewind takes its ball away", async () => {
    let decisions = [decision()];
    const get = vi.fn(async () => data({ ball: 3, decisions }));
    render(<BallDecisionsCard matchId="m1" ball={3} client={client(get)} />);
    expect(await screen.findByTestId("ball-decisions")).toBeTruthy();
    decisions = [];
    await act(async () => {
      useMatchStore.setState({ lastSeq: 1, balls: [{ seq: 1 } as never] });
      await new Promise((r) => setTimeout(r, 700));
    });
    expect(screen.queryByTestId("ball-decisions")).toBeNull();
  });

  it("the sheet says so when the ball has not been replayed", async () => {
    render(<DecisionSheet matchId="m1" ball={50} onClose={() => {}} client={client(vi.fn().mockResolvedValue(data({ ball: 50 })))} />);
    expect(await screen.findByTestId("decision-gone")).toBeTruthy();
  });

  it("the Field card explains the highlighted ball without linking to itself", async () => {
    render(<BallDecisionsCard matchId="m1" ball={3} client={client(vi.fn().mockResolvedValue(data({ ball: 3, decisions: [decision()] })))} />);
    expect(await screen.findByTestId("ball-decisions")).toBeTruthy();
    expect(screen.queryByTestId("field-link")).toBeNull();
  });

  it("the Field card stays hidden for a ball with no decision", async () => {
    const get = vi.fn().mockResolvedValue(data({ ball: 9 }));
    render(<BallDecisionsCard matchId="m1" ball={9} client={client(get)} />);
    await act(async () => {
      await new Promise((r) => setTimeout(r, 10));
    });
    expect(get).toHaveBeenCalled();
    expect(screen.queryByTestId("ball-decisions")).toBeNull();
  });
});
