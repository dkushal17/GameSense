"""Unit & full-match validation tests for A1 Micro-task 2 decision detection."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from cricinsights.adapters.feeds.replay.commentary_file import load_commentary
from cricinsights.adapters.feeds.replay.cricsheet_loader import load_match_file
from cricinsights.adapters.feeds.replay.players_file import load_player_profiles
from cricinsights.adapters.parsing.commentary_parser import CommentaryParser, load_phrase_map
from cricinsights.config import (
    Settings,
    load_conditions_config,
    load_decision_config,
    load_field_zones,
)
from cricinsights.domain.decisions.detector import (
    DecisionConfig,
    DecisionKind,
    DeliveryDecisionInput,
    MatchDecisionMetadata,
    detect_decisions,
)
from cricinsights.domain.venue.history import BowlerType


def _cfg() -> DecisionConfig:
    return load_decision_config(Settings().config_dir)


def _sample_delivery(**overrides: object) -> DeliveryDecisionInput:
    base: dict[str, object] = {
        "seq": 1,
        "innings_no": 1,
        "over_no": 0,
        "ball_in_over": 1,
        "legal_ball": True,
        "label": "0.1",
        "batting_team_id": "gt",
        "bowling_team_id": "rcb",
        "bowling_team_name": "RCB",
        "captain_id": "cap1",
        "captain_name": "RM Patidar",
        "striker_id": "bat1",
        "striker_name": "Shubman Gill",
        "bowler_id": "b1",
        "bowler_name": "B Kumar",
        "bowler_type": "pace",
        "bowler_style": "Right-arm medium",
        "runs_bat": 0,
        "is_boundary": False,
        "is_four": False,
        "is_six": False,
        "is_wicket": False,
        "is_wide": False,
        "zone_name": None,
        "zone_depth": None,
        "commentary": "",
        "impact_sub_in_name": None,
        "impact_sub_out_name": None,
        "batting_order_deviation": None,
    }
    base.update(overrides)
    return DeliveryDecisionInput(**base)  # type: ignore[arg-type]


def test_detects_only_supported_decisions_never_fabricates_absent_cues() -> None:
    cfg = _cfg()
    zones = load_field_zones(Settings().config_dir)
    meta = MatchDecisionMetadata(
        toss_winner_id="rcb",
        toss_winner_name="RCB",
        toss_decision="field",
        boundary=zones.boundary,
    )

    # A beaten outside-off dot must NOT fabricate shot selection, defense, yorker, or field change.
    beaten_dot = _sample_delivery(
        seq=1,
        commentary=(
            "Kumar to Gill, no run. Beaten outside off stump, no stroke offered? No, swung past."
        ),
    )
    out = detect_decisions([beaten_dot], meta, cfg)
    kinds = {d.kind for d in out}
    assert DecisionKind.TOSS_DECISION in kinds
    assert DecisionKind.DEFENSIVE_BATTING not in kinds
    assert DecisionKind.SHOT_SELECTION not in kinds
    assert DecisionKind.YORKER_USAGE not in kinds
    assert DecisionKind.WICKET_ANGLE_CHANGE not in kinds
    assert DecisionKind.FIELD_PLACEMENT_MENTION not in kinds


def test_detects_captain_batter_and_bowler_decisions_across_cues() -> None:
    cfg = _cfg()
    zones = load_field_zones(Settings().config_dir)
    meta = MatchDecisionMetadata(
        toss_winner_id="rcb",
        toss_winner_name="RCB",
        toss_decision="field",
        boundary=zones.boundary,
    )

    deliveries = [
        _sample_delivery(
            seq=1,
            over_no=0,
            label="0.1",
            runs_bat=1,
            commentary="Defended cleanly and worked to mid-on; sent back on second attempt.",
            zone_name="Mid-wicket",
            zone_depth="inner",
        ),
        _sample_delivery(
            seq=2,
            over_no=1,
            label="1.1",
            bowler_id="spin1",
            bowler_name="KH Pandya",
            bowler_type="spin",
            bowler_style="Slow left-arm orthodox",
            runs_bat=6,
            is_boundary=True,
            is_six=True,
            zone_name="Mid-wicket",
            zone_depth="outer",
            commentary=(
                "Fuller on leg stump, swept high over deep midwicket into the vacant cow corner."
            ),
            impact_sub_in_name="VR Iyer",
            impact_sub_out_name="JA Duffy",
        ),
        _sample_delivery(
            seq=3,
            over_no=1,
            label="1.2",
            bowler_id="b1",
            bowler_name="B Kumar",
            bowler_type="pace",
            runs_bat=0,
            commentary="Round the wicket, slower bouncer outside off.",
        ),
        _sample_delivery(
            seq=4,
            over_no=1,
            label="1.3",
            bowler_id="b1",
            bowler_name="B Kumar",
            bowler_type="pace",
            runs_bat=0,
            commentary="Fast yorker on middle stump, defended straight back.",
        ),
    ]
    out = detect_decisions(deliveries, meta, cfg)
    kinds = {d.kind for d in out}
    assert {
        DecisionKind.TOSS_DECISION,
        DecisionKind.BOWLING_CHANGE,
        DecisionKind.SPIN_VS_PACE_SELECTION,
        DecisionKind.BATTING_ORDER_OR_SUB,
        DecisionKind.FIELD_PLACEMENT_MENTION,
        DecisionKind.SHOT_SELECTION,
        DecisionKind.SCORING_ZONE_SELECTION,
        DecisionKind.TARGETING_SHORTER_BOUNDARY,
        DecisionKind.ATTACKING_BOWLING_TYPE,
        DecisionKind.STRIKE_ROTATION,
        DecisionKind.DEFENSIVE_BATTING,
        DecisionKind.DECLINING_RUN,
        DecisionKind.YORKER_USAGE,
        DecisionKind.BOUNCER_USAGE,
        DecisionKind.SLOWER_DELIVERY,
        DecisionKind.WICKET_ANGLE_CHANGE,
        DecisionKind.LINE_LENGTH_CHANGE,
        DecisionKind.APPROACH_CHANGE,
    }.issubset(kinds)


def test_real_ipl_2026_final_decisions_and_prefix_replay_determinism() -> None:
    s = Settings()
    loaded = load_match_file(s.match_file)
    zones = load_field_zones(s.config_dir)
    style_rules = load_conditions_config(s.config_dir)
    cfg = load_decision_config(s.config_dir)
    commentary_path = Path(__file__).parents[2] / "data" / "commentary" / "1535465.txt"
    players_path = Path(__file__).parents[2] / "data" / "players" / "1535465.yaml"

    parser = CommentaryParser(load_phrase_map(s.config_dir, zones), zones)
    rec, events = load_commentary(commentary_path, loaded.record, loaded.events, parser)
    rec = load_player_profiles(players_path, rec)

    styles: dict[str, str | None] = {}
    captains: dict[str, tuple[str, str]] = {}
    for sh in (rec.match.home, rec.match.away):
        for entry in sh.players:
            styles[entry.player.id] = entry.player.bowling_style
            if entry.is_captain:
                captains[sh.team.id] = (entry.player.id, entry.player.name)

    subs_by_seq = {sub.seq: sub for sub in rec.impact_subs}
    inputs: list[DeliveryDecisionInput] = []
    for ev in events:
        plan = rec.plan_for(ev.innings_no)
        assert plan is not None
        bowl_team = rec.match.sheet_for(plan.bowling_team_id).team
        cap_id, cap_name = captains.get(bowl_team.id, (None, None))
        bid = str(ev.bowler_id)
        sid = str(ev.striker_id)
        raw_style = styles.get(bid)
        b_type_enum = style_rules.type_of(raw_style)
        b_type: str = (
            "pace"
            if b_type_enum is BowlerType.PACE
            else ("spin" if b_type_enum is BowlerType.SPIN else "unknown")
        )
        sub = subs_by_seq.get(ev.seq)
        zone_id = ev.placement.zone if ev.placement else None
        zone_name = zones.zone(zone_id).name if zone_id is not None else None
        zone_depth = ev.placement.depth if ev.placement else None
        is_four = ev.is_boundary and ev.runs_bat == 4
        is_six = ev.is_boundary and ev.runs_bat == 6
        inputs.append(
            DeliveryDecisionInput(
                seq=ev.seq,
                innings_no=ev.innings_no,
                over_no=ev.over_no,
                ball_in_over=ev.ball_in_over,
                legal_ball=ev.legal_ball,
                label=f"{ev.over_no}.{ev.ball_in_over}",
                batting_team_id=plan.batting_team_id,
                bowling_team_id=plan.bowling_team_id,
                bowling_team_name=bowl_team.short_name,
                captain_id=cap_id,
                captain_name=cap_name,
                striker_id=sid,
                striker_name=rec.names[sid],
                bowler_id=bid,
                bowler_name=rec.names[bid],
                bowler_type=b_type,  # type: ignore[arg-type]
                bowler_style=raw_style,
                runs_bat=ev.runs_bat,
                is_boundary=ev.is_boundary,
                is_four=is_four,
                is_six=is_six,
                is_wicket=ev.wicket is not None,
                is_wide=ev.extras_type == "wide",
                zone_name=zone_name,
                zone_depth=zone_depth,
                commentary=ev.commentary or "",
                impact_sub_in_name=rec.names[sub.player_in_id] if sub else None,
                impact_sub_out_name=rec.names[sub.player_out_id] if sub else None,
            )
        )

    toss = rec.match.toss
    assert toss is not None
    meta = MatchDecisionMetadata(
        toss_winner_id=toss.winner_team_id,
        toss_winner_name=rec.match.sheet_for(toss.winner_team_id).team.short_name,
        toss_decision=toss.decision.value,
        boundary=zones.boundary,
    )

    all_decisions = detect_decisions(inputs, meta, cfg)
    counts = Counter(d.kind for d in all_decisions)
    assert counts[DecisionKind.TOSS_DECISION] == 1
    assert counts[DecisionKind.BATTING_ORDER_OR_SUB] == 2
    assert counts[DecisionKind.BOWLING_CHANGE] >= 15
    assert counts[DecisionKind.SPIN_VS_PACE_SELECTION] >= 5
    assert counts[DecisionKind.SCORING_ZONE_SELECTION] >= 180
    assert counts[DecisionKind.WICKET_ANGLE_CHANGE] == 3

    # Prefix [1..124] must match decisions <= 124 on full match (no future leakage).
    prefix_decisions = detect_decisions(inputs[:124], meta, cfg)
    assert prefix_decisions == tuple(d for d in all_decisions if d.seq <= 124)
