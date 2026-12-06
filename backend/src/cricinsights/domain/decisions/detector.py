"""Deterministic tactical decision detector from verified events and commentary cues (A1 MT.2).

Pure Python stdlib only. Only classifies decisions supported by structured match state
or explicit commentary phrases; never fabricates unstated field changes or player intentions.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

from cricinsights.domain.errors import InvalidConfigError
from cricinsights.domain.fieldview.zones import BoundaryDimensions

DecisionRole = Literal["captain", "batter", "bowler"]


class DecisionKind(StrEnum):
    # Captain
    TOSS_DECISION = "toss_decision"
    BOWLING_CHANGE = "bowling_change"
    SPIN_VS_PACE_SELECTION = "spin_vs_pace_selection"
    BATTING_ORDER_OR_SUB = "batting_order_or_sub"
    FIELD_PLACEMENT_MENTION = "field_placement_mention"
    # Batter
    SHOT_SELECTION = "shot_selection"
    SCORING_ZONE_SELECTION = "scoring_zone_selection"
    TARGETING_SHORTER_BOUNDARY = "targeting_shorter_boundary"
    ATTACKING_BOWLING_TYPE = "attacking_bowling_type"
    STRIKE_ROTATION = "strike_rotation"
    DEFENSIVE_BATTING = "defensive_batting"
    DECLINING_RUN = "declining_run"
    # Bowler
    YORKER_USAGE = "yorker_usage"
    BOUNCER_USAGE = "bouncer_usage"
    SLOWER_DELIVERY = "slower_delivery"
    LINE_LENGTH_CHANGE = "line_length_change"
    WICKET_ANGLE_CHANGE = "wicket_angle_change"
    APPROACH_CHANGE = "approach_change"


@dataclass(frozen=True, slots=True)
class CueRule:
    name: str
    keywords: tuple[str, ...]
    aggressive: bool = False


@dataclass(frozen=True, slots=True)
class DecisionConfig:
    version: str
    min_historical_sample: int
    square_off_zones: frozenset[str]
    square_leg_zones: frozenset[str]
    behind_zones: frozenset[str]
    shot_patterns: tuple[CueRule, ...]
    line_patterns: tuple[CueRule, ...]
    length_patterns: tuple[CueRule, ...]
    variation_patterns: tuple[CueRule, ...]
    angle_patterns: tuple[CueRule, ...]
    field_mention_patterns: tuple[str, ...]
    decline_run_patterns: tuple[str, ...]

    def __post_init__(self) -> None:
        if self.min_historical_sample < 1:
            raise InvalidConfigError("decision_explainer: min_historical_sample must be >= 1")


@dataclass(frozen=True, slots=True)
class MatchDecisionMetadata:
    toss_winner_id: str | None
    toss_winner_name: str | None
    toss_decision: str | None
    boundary: BoundaryDimensions | None = None


@dataclass(frozen=True, slots=True)
class DeliveryDecisionInput:
    seq: int
    innings_no: int
    over_no: int  # 0-based
    ball_in_over: int
    legal_ball: bool
    label: str
    batting_team_id: str
    bowling_team_id: str
    bowling_team_name: str
    captain_id: str | None
    captain_name: str | None
    striker_id: str
    striker_name: str
    bowler_id: str
    bowler_name: str
    bowler_type: Literal["pace", "spin", "unknown"]
    bowler_style: str | None
    runs_bat: int
    is_boundary: bool
    is_four: bool
    is_six: bool
    is_wicket: bool
    is_wide: bool
    zone_name: str | None
    zone_depth: Literal["inner", "outer"] | None
    commentary: str
    impact_sub_in_name: str | None = None
    impact_sub_out_name: str | None = None
    batting_order_deviation: str | None = None


@dataclass(frozen=True, slots=True)
class DetectedDecision:
    decision_id: str
    seq: int
    innings_no: int
    over_no: int  # 0-based (0 for pre-match toss)
    ball_label: str
    role: DecisionRole
    kind: DecisionKind
    actor_id: str
    actor_name: str
    title: str
    evidence: tuple[str, ...]
    extracted_tags: dict[str, str]


def _match_cue(text: str, rules: Sequence[CueRule]) -> CueRule | None:
    lowered = text.lower()
    best: tuple[int, CueRule] | None = None
    for rule in rules:
        for kw in rule.keywords:
            pattern = r"\b" + re.escape(kw.lower()) + r"\b"
            if re.search(pattern, lowered) and (best is None or len(kw) > best[0]):
                best = (len(kw), rule)
    return best[1] if best else None


def _match_phrases(text: str, phrases: Sequence[str]) -> tuple[str, ...]:
    lowered = text.lower()
    hits: list[str] = []
    for p in phrases:
        if re.search(r"\b" + re.escape(p.lower()) + r"\b", lowered):
            hits.append(p)
    return tuple(hits)


def _shorter_boundary_info(
    zone_name: str,
    cfg: DecisionConfig,
    boundary: BoundaryDimensions | None,
) -> tuple[str, float] | None:
    if boundary is None:
        return None
    straight = boundary.straight_m
    if zone_name in cfg.square_off_zones and boundary.off_square_m < straight:
        return "square off-side boundary", boundary.off_square_m
    if zone_name in cfg.square_leg_zones and boundary.leg_square_m < straight:
        return "square leg-side boundary", boundary.leg_square_m
    if zone_name in cfg.behind_zones and boundary.behind_m < straight:
        return "behind-wicket boundary", boundary.behind_m
    return None


def detect_decisions(
    deliveries: Sequence[DeliveryDecisionInput],
    meta: MatchDecisionMetadata,
    cfg: DecisionConfig,
) -> tuple[DetectedDecision, ...]:
    """Detect completed Captain, Batter, and Bowler decisions strictly in replay order."""
    decisions: list[DetectedDecision] = []

    if meta.toss_winner_name and meta.toss_decision:
        decisions.append(
            DetectedDecision(
                decision_id=f"0:captain:{DecisionKind.TOSS_DECISION.value}",
                seq=0,
                innings_no=0,
                over_no=0,
                ball_label="Toss",
                role="captain",
                kind=DecisionKind.TOSS_DECISION,
                actor_id=meta.toss_winner_id or "captain",
                actor_name=meta.toss_winner_name,
                title=f"{meta.toss_winner_name} won toss and chose to {meta.toss_decision}",
                evidence=(f"Verified match toss record: elected to {meta.toss_decision} first",),
                extracted_tags={"decision": meta.toss_decision},
            )
        )

    # Track prior state strictly backward-looking per innings so prefix replay is identical.
    seen_overs: set[tuple[int, int]] = set()
    bowler_at_end: dict[tuple[int, int], str] = {}
    bowlers_used: dict[int, set[str]] = {}
    prev_over_type: dict[int, Literal["pace", "spin", "unknown"]] = {}
    bowler_prev_cues: dict[tuple[int, str], tuple[str | None, str | None, str | None]] = {}

    for d in deliveries:
        cap_id = d.captain_id or d.bowling_team_id
        cap_name = d.captain_name or f"{d.bowling_team_name} captain"

        # --- Captain: Impact Sub / Verified Batting Order Change ---
        if d.impact_sub_in_name:
            sub_detail = (
                f"Impact Player sub: {d.impact_sub_in_name} replaced {d.impact_sub_out_name}"
                if d.impact_sub_out_name
                else f"Impact Player introduced: {d.impact_sub_in_name}"
            )
            decisions.append(
                DetectedDecision(
                    decision_id=f"{d.seq}:captain:{DecisionKind.BATTING_ORDER_OR_SUB.value}",
                    seq=d.seq,
                    innings_no=d.innings_no,
                    over_no=d.over_no,
                    ball_label=d.label,
                    role="captain",
                    kind=DecisionKind.BATTING_ORDER_OR_SUB,
                    actor_id=cap_id,
                    actor_name=cap_name,
                    title=sub_detail,
                    evidence=("Verified replacement event (Impact Player)",),
                    extracted_tags={"player_in": d.impact_sub_in_name},
                )
            )
        elif d.batting_order_deviation:
            decisions.append(
                DetectedDecision(
                    decision_id=f"{d.seq}:captain:{DecisionKind.BATTING_ORDER_OR_SUB.value}",
                    seq=d.seq,
                    innings_no=d.innings_no,
                    over_no=d.over_no,
                    ball_label=d.label,
                    role="captain",
                    kind=DecisionKind.BATTING_ORDER_OR_SUB,
                    actor_id=cap_id,
                    actor_name=cap_name,
                    title=d.batting_order_deviation,
                    evidence=(d.batting_order_deviation,),
                    extracted_tags={"batter": d.striker_name},
                )
            )

        # --- Captain: Bowling change & Spin vs Pace selection (first delivery of each over) ---
        over_key = (d.innings_no, d.over_no)
        if over_key not in seen_overs:
            seen_overs.add(over_key)
            end = d.over_no % 2
            end_key = (d.innings_no, end)
            used = bowlers_used.setdefault(d.innings_no, set())
            prev_end_bowler = bowler_at_end.get(end_key)
            is_new_bowler = d.bowler_id not in used
            is_end_change = prev_end_bowler is not None and prev_end_bowler != d.bowler_id

            if d.over_no >= 1 and (is_new_bowler or is_end_change):
                ev_parts = [f"Over {d.over_no + 1} assigned to {d.bowler_name}"]
                if prev_end_bowler and is_end_change:
                    ev_parts.append(f"Replaced previous bowler at End {end + 1}")
                if is_new_bowler:
                    ev_parts.append("First over of spell in this innings")
                decisions.append(
                    DetectedDecision(
                        decision_id=f"{d.seq}:captain:{DecisionKind.BOWLING_CHANGE.value}",
                        seq=d.seq,
                        innings_no=d.innings_no,
                        over_no=d.over_no,
                        ball_label=d.label,
                        role="captain",
                        kind=DecisionKind.BOWLING_CHANGE,
                        actor_id=cap_id,
                        actor_name=cap_name,
                        title=f"Introduced {d.bowler_name} for Over {d.over_no + 1}",
                        evidence=tuple(ev_parts),
                        extracted_tags={
                            "bowler": d.bowler_name,
                            "bowler_type": d.bowler_type,
                            "over": str(d.over_no + 1),
                        },
                    )
                )

            prev_type = prev_over_type.get(d.innings_no)
            switched_type = (
                prev_type is not None
                and prev_type != "unknown"
                and d.bowler_type != "unknown"
                and prev_type != d.bowler_type
            )
            if switched_type:
                assert prev_type is not None
                decisions.append(
                    DetectedDecision(
                        decision_id=(
                            f"{d.seq}:captain:{DecisionKind.SPIN_VS_PACE_SELECTION.value}"
                        ),
                        seq=d.seq,
                        innings_no=d.innings_no,
                        over_no=d.over_no,
                        ball_label=d.label,
                        role="captain",
                        kind=DecisionKind.SPIN_VS_PACE_SELECTION,
                        actor_id=cap_id,
                        actor_name=cap_name,
                        title=(
                            f"Switched from {prev_type} to {d.bowler_type} "
                            f"({d.bowler_name}, Over {d.over_no + 1})"
                        ),
                        evidence=(
                            f"Previous over bowled by {prev_type}; Over {d.over_no + 1} "
                            f"uses {d.bowler_style or d.bowler_type}",
                        ),
                        extracted_tags={"from": prev_type, "to": d.bowler_type},
                    )
                )

            bowler_at_end[end_key] = d.bowler_id
            used.add(d.bowler_id)
            if d.bowler_type != "unknown":
                prev_over_type[d.innings_no] = d.bowler_type

        # --- Captain: Verified field mention in commentary ---
        field_hits = _match_phrases(d.commentary, cfg.field_mention_patterns)
        if field_hits:
            decisions.append(
                DetectedDecision(
                    decision_id=(f"{d.seq}:captain:{DecisionKind.FIELD_PLACEMENT_MENTION.value}"),
                    seq=d.seq,
                    innings_no=d.innings_no,
                    over_no=d.over_no,
                    ball_label=d.label,
                    role="captain",
                    kind=DecisionKind.FIELD_PLACEMENT_MENTION,
                    actor_id=cap_id,
                    actor_name=cap_name,
                    title=f"Commentary field reference: {', '.join(field_hits)}",
                    evidence=(f"Commentary notes: {'; '.join(field_hits)}",),
                    extracted_tags={"field_cues": ", ".join(field_hits)},
                )
            )

        # --- Batter decisions (wides are not faced as regular shots) ---
        shot_rule = None if d.is_wide else _match_cue(d.commentary, cfg.shot_patterns)
        if shot_rule is not None:
            decisions.append(
                DetectedDecision(
                    decision_id=f"{d.seq}:batter:{DecisionKind.SHOT_SELECTION.value}",
                    seq=d.seq,
                    innings_no=d.innings_no,
                    over_no=d.over_no,
                    ball_label=d.label,
                    role="batter",
                    kind=DecisionKind.SHOT_SELECTION,
                    actor_id=d.striker_id,
                    actor_name=d.striker_name,
                    title=f"{d.striker_name} played '{shot_rule.name.replace('_', ' ')}'",
                    evidence=(f"Explicit shot cue in commentary: {shot_rule.name}",),
                    extracted_tags={
                        "shot": shot_rule.name,
                        "aggressive": str(shot_rule.aggressive).lower(),
                    },
                )
            )

        if d.zone_name is not None and not d.is_wide:
            depth_text = f" ({d.zone_depth})" if d.zone_depth else ""
            decisions.append(
                DetectedDecision(
                    decision_id=(f"{d.seq}:batter:{DecisionKind.SCORING_ZONE_SELECTION.value}"),
                    seq=d.seq,
                    innings_no=d.innings_no,
                    over_no=d.over_no,
                    ball_label=d.label,
                    role="batter",
                    kind=DecisionKind.SCORING_ZONE_SELECTION,
                    actor_id=d.striker_id,
                    actor_name=d.striker_name,
                    title=f"Directed ball into {d.zone_name}{depth_text}",
                    evidence=(f"Commentary placement maps to {d.zone_name}{depth_text}",),
                    extracted_tags={"zone": d.zone_name, "depth": d.zone_depth or ""},
                )
            )
            short_info = _shorter_boundary_info(d.zone_name, cfg, meta.boundary)
            if short_info is not None and (d.is_boundary or (shot_rule and shot_rule.aggressive)):
                side_desc, dist_m = short_info
                straight_m = meta.boundary.straight_m if meta.boundary else 75.0
                decisions.append(
                    DetectedDecision(
                        decision_id=(
                            f"{d.seq}:batter:{DecisionKind.TARGETING_SHORTER_BOUNDARY.value}"
                        ),
                        seq=d.seq,
                        innings_no=d.innings_no,
                        over_no=d.over_no,
                        ball_label=d.label,
                        role="batter",
                        kind=DecisionKind.TARGETING_SHORTER_BOUNDARY,
                        actor_id=d.striker_id,
                        actor_name=d.striker_name,
                        title=(f"Targeted shorter {side_desc} ({d.zone_name}, ~{dist_m:.0f} m)"),
                        evidence=(
                            f"Zone {d.zone_name} (~{dist_m:.0f} m illustrative) vs "
                            f"straight (~{straight_m:.0f} m)",
                        ),
                        extracted_tags={
                            "zone": d.zone_name,
                            "boundary_distance_m": f"{dist_m:.0f}",
                        },
                    )
                )

        if (
            not d.is_wide
            and d.bowler_type != "unknown"
            and (d.is_boundary or (shot_rule is not None and shot_rule.aggressive))
        ):
            atk_kind = (
                "boundary" if d.is_boundary else (shot_rule.name if shot_rule else "aggressive")
            )
            decisions.append(
                DetectedDecision(
                    decision_id=f"{d.seq}:batter:{DecisionKind.ATTACKING_BOWLING_TYPE.value}",
                    seq=d.seq,
                    innings_no=d.innings_no,
                    over_no=d.over_no,
                    ball_label=d.label,
                    role="batter",
                    kind=DecisionKind.ATTACKING_BOWLING_TYPE,
                    actor_id=d.striker_id,
                    actor_name=d.striker_name,
                    title=f"{d.striker_name} attacked {d.bowler_type} ({d.bowler_name})",
                    evidence=(
                        f"Attacking stroke ({atk_kind}) against {d.bowler_style or d.bowler_type}",
                    ),
                    extracted_tags={"bowler_type": d.bowler_type},
                )
            )

        if d.legal_ball and not d.is_boundary and not d.is_wicket and d.runs_bat in (1, 2, 3):
            decisions.append(
                DetectedDecision(
                    decision_id=f"{d.seq}:batter:{DecisionKind.STRIKE_ROTATION.value}",
                    seq=d.seq,
                    innings_no=d.innings_no,
                    over_no=d.over_no,
                    ball_label=d.label,
                    role="batter",
                    kind=DecisionKind.STRIKE_ROTATION,
                    actor_id=d.striker_id,
                    actor_name=d.striker_name,
                    title=f"Rotated strike for {d.runs_bat} run(s)",
                    evidence=(f"Scored {d.runs_bat} non-boundary run(s) off legal delivery",),
                    extracted_tags={"runs_bat": str(d.runs_bat)},
                )
            )

        if (
            d.legal_ball
            and d.runs_bat == 0
            and not d.is_wicket
            and shot_rule is not None
            and shot_rule.name in ("defend", "leave")
        ):
            decisions.append(
                DetectedDecision(
                    decision_id=f"{d.seq}:batter:{DecisionKind.DEFENSIVE_BATTING.value}",
                    seq=d.seq,
                    innings_no=d.innings_no,
                    over_no=d.over_no,
                    ball_label=d.label,
                    role="batter",
                    kind=DecisionKind.DEFENSIVE_BATTING,
                    actor_id=d.striker_id,
                    actor_name=d.striker_name,
                    title=f"{d.striker_name} opted for defensive/leave action ({shot_rule.name})",
                    evidence=(f"Verified {shot_rule.name} cue on dot delivery",),
                    extracted_tags={"action": shot_rule.name},
                )
            )

        decline_hits = _match_phrases(d.commentary, cfg.decline_run_patterns)
        if decline_hits:
            decisions.append(
                DetectedDecision(
                    decision_id=f"{d.seq}:batter:{DecisionKind.DECLINING_RUN.value}",
                    seq=d.seq,
                    innings_no=d.innings_no,
                    over_no=d.over_no,
                    ball_label=d.label,
                    role="batter",
                    kind=DecisionKind.DECLINING_RUN,
                    actor_id=d.striker_id,
                    actor_name=d.striker_name,
                    title=f"Run declined / batter sent back ({', '.join(decline_hits)})",
                    evidence=(f"Commentary notes: {', '.join(decline_hits)}",),
                    extracted_tags={"cue": decline_hits[0]},
                )
            )

        # --- Bowler decisions ---
        line_rule = _match_cue(d.commentary, cfg.line_patterns)
        length_rule = _match_cue(d.commentary, cfg.length_patterns)
        var_rule = _match_cue(d.commentary, cfg.variation_patterns)
        angle_rule = _match_cue(d.commentary, cfg.angle_patterns)

        if length_rule is not None and length_rule.name == "yorker":
            decisions.append(
                DetectedDecision(
                    decision_id=f"{d.seq}:bowler:{DecisionKind.YORKER_USAGE.value}",
                    seq=d.seq,
                    innings_no=d.innings_no,
                    over_no=d.over_no,
                    ball_label=d.label,
                    role="bowler",
                    kind=DecisionKind.YORKER_USAGE,
                    actor_id=d.bowler_id,
                    actor_name=d.bowler_name,
                    title=f"{d.bowler_name} executed yorker length",
                    evidence=("Explicit yorker cue in commentary",),
                    extracted_tags={
                        "length": "yorker",
                        "line": line_rule.name if line_rule else "",
                    },
                )
            )
        elif length_rule is not None and length_rule.name == "short_bouncer":
            decisions.append(
                DetectedDecision(
                    decision_id=f"{d.seq}:bowler:{DecisionKind.BOUNCER_USAGE.value}",
                    seq=d.seq,
                    innings_no=d.innings_no,
                    over_no=d.over_no,
                    ball_label=d.label,
                    role="bowler",
                    kind=DecisionKind.BOUNCER_USAGE,
                    actor_id=d.bowler_id,
                    actor_name=d.bowler_name,
                    title=f"{d.bowler_name} tested batter with short/bouncer length",
                    evidence=("Explicit short/bouncer cue in commentary",),
                    extracted_tags={
                        "length": "short_bouncer",
                        "line": line_rule.name if line_rule else "",
                    },
                )
            )

        if var_rule is not None and var_rule.name == "slower":
            decisions.append(
                DetectedDecision(
                    decision_id=f"{d.seq}:bowler:{DecisionKind.SLOWER_DELIVERY.value}",
                    seq=d.seq,
                    innings_no=d.innings_no,
                    over_no=d.over_no,
                    ball_label=d.label,
                    role="bowler",
                    kind=DecisionKind.SLOWER_DELIVERY,
                    actor_id=d.bowler_id,
                    actor_name=d.bowler_name,
                    title=f"{d.bowler_name} took pace off (slower ball)",
                    evidence=("Explicit slower/pace-off cue in commentary",),
                    extracted_tags={"variation": "slower"},
                )
            )

        if angle_rule is not None:
            decisions.append(
                DetectedDecision(
                    decision_id=f"{d.seq}:bowler:{DecisionKind.WICKET_ANGLE_CHANGE.value}",
                    seq=d.seq,
                    innings_no=d.innings_no,
                    over_no=d.over_no,
                    ball_label=d.label,
                    role="bowler",
                    kind=DecisionKind.WICKET_ANGLE_CHANGE,
                    actor_id=d.bowler_id,
                    actor_name=d.bowler_name,
                    title=f"{d.bowler_name} bowled {angle_rule.name.replace('_', ' ')}",
                    evidence=(f"Explicit angle cue: {angle_rule.name}",),
                    extracted_tags={"angle": angle_rule.name},
                )
            )

        b_key = (d.innings_no, d.bowler_id)
        prev_line, prev_len, prev_var = bowler_prev_cues.get(b_key, (None, None, None))
        cur_line = line_rule.name if line_rule else None
        cur_len = length_rule.name if length_rule else None
        cur_var = var_rule.name if var_rule else None

        line_changed = prev_line is not None and cur_line is not None and prev_line != cur_line
        len_changed = prev_len is not None and cur_len is not None and prev_len != cur_len
        if line_changed or len_changed:
            parts: list[str] = []
            if len_changed:
                parts.append(f"length {prev_len} -> {cur_len}")
            if line_changed:
                parts.append(f"line {prev_line} -> {cur_line}")
            decisions.append(
                DetectedDecision(
                    decision_id=f"{d.seq}:bowler:{DecisionKind.LINE_LENGTH_CHANGE.value}",
                    seq=d.seq,
                    innings_no=d.innings_no,
                    over_no=d.over_no,
                    ball_label=d.label,
                    role="bowler",
                    kind=DecisionKind.LINE_LENGTH_CHANGE,
                    actor_id=d.bowler_id,
                    actor_name=d.bowler_name,
                    title=f"{d.bowler_name} adjusted {'; '.join(parts)}".replace("_", " "),
                    evidence=tuple(parts),
                    extracted_tags={
                        "line": cur_line or "",
                        "length": cur_len or "",
                    },
                )
            )

        if cur_var is not None and prev_var != cur_var:
            decisions.append(
                DetectedDecision(
                    decision_id=f"{d.seq}:bowler:{DecisionKind.APPROACH_CHANGE.value}",
                    seq=d.seq,
                    innings_no=d.innings_no,
                    over_no=d.over_no,
                    ball_label=d.label,
                    role="bowler",
                    kind=DecisionKind.APPROACH_CHANGE,
                    actor_id=d.bowler_id,
                    actor_name=d.bowler_name,
                    title=f"{d.bowler_name} switched approach ({cur_var.replace('_', ' ')})",
                    evidence=(f"Introduced variation: {cur_var}",),
                    extracted_tags={"variation": cur_var},
                )
            )

        bowler_prev_cues[b_key] = (
            cur_line or prev_line,
            cur_len or prev_len,
            cur_var,
        )

    return tuple(decisions)
