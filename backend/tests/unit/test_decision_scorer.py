"""Unit & full-match replay tests for A1 Micro-task 4 contextual factor scoring."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from cricinsights.adapters.feeds.replay.commentary_file import load_commentary
from cricinsights.adapters.feeds.replay.cricsheet_loader import load_match_file
from cricinsights.adapters.feeds.replay.players_file import load_player_profiles
from cricinsights.adapters.parsing.commentary_parser import CommentaryParser, load_phrase_map
from cricinsights.config import (
    REPO_ROOT,
    Settings,
    load_conditions_config,
    load_decision_config,
    load_decision_scoring_config,
    load_field_zones,
    load_historical_features,
    load_pitch_defaults,
)
from cricinsights.domain.decisions.detector import (
    DecisionConfig,
    DecisionKind,
    DeliveryDecisionInput,
    DetectedDecision,
    MatchDecisionMetadata,
    detect_decisions,
)
from cricinsights.domain.decisions.historical import (
    HistoricalBatterStat,
    HistoricalBowlerStat,
    HistoricalFeatureTables,
    HistoricalMatchupStat,
)
from cricinsights.domain.decisions.scorer import (
    ALL_FACTOR_KEYS,
    DecisionScoringConfig,
    FactorStance,
    PitchDewContext,
    PreDecisionSituation,
    reconstruct_pre_decision_situations,
    score_decision_factors,
    score_match_decisions,
)
from cricinsights.domain.fieldview.zones import BoundaryDimensions
from cricinsights.domain.venue.history import BowlerType


def _dec_cfg() -> DecisionConfig:
    return load_decision_config(Settings().config_dir)


def _score_cfg() -> DecisionScoringConfig:
    return load_decision_scoring_config(Settings().config_dir)


def _boundary() -> BoundaryDimensions:
    b = load_field_zones(Settings().config_dir).boundary
    assert b is not None
    return b


def _base_situation(**overrides: object) -> PreDecisionSituation:
    base: dict[str, object] = {
        "seq": 50,
        "innings_no": 2,
        "over_no": 12,
        "legal_balls_bowled": 72,
        "max_legal_balls": 120,
        "runs": 100,
        "wickets": 2,
        "target": 190,
        "phase": "middle",
        "current_run_rate": 8.33,
        "required_run_rate": 11.25,
        "balls_remaining": 48,
        "striker_id": "bat1",
        "striker_name": "V Kohli",
        "bowler_id": "bwl1",
        "bowler_name": "Rashid Khan",
        "bowler_type": "spin",
        "bowler_style": "Legbreak googly",
        "bowler_balls_bowled_before": 12,
        "max_balls_per_bowler": 24,
        "pressure_pi": 66,
        "pressure_band": "high",
        "dot_streak": 3,
        "balls_since_boundary": 11,
        "recent_wickets": 0,
        "recent_boundaries": 0,
        "previous_delivery_runs": 0,
        "previous_delivery_zone": None,
        "previous_bowler_id": "bwl0",
        "previous_bowler_type": "pace",
        "decision_zone": "Cover",
        "decision_zone_depth": "outer",
        "field_cue_text": None,
        "delivery_line_cue": None,
        "delivery_length_cue": None,
        "delivery_variation_cue": None,
        "delivery_angle_cue": None,
        "shot_cue": "drive",
        "boundary": _boundary(),
        "pitch_dew": PitchDewContext(
            pitch_summary="Flat and dry",
            expected_pace="Slower later",
            expected_spin="Moderate grip",
            dew_category="High",
            dew_score=5,
            dew_max_score=6,
        ),
    }
    base.update(overrides)
    return PreDecisionSituation(**base)  # type: ignore[arg-type]


def _decision(**overrides: object) -> DetectedDecision:
    base: dict[str, object] = {
        "decision_id": "dec:50:target_short",
        "seq": 50,
        "innings_no": 2,
        "over_no": 12,
        "ball_label": "12.1",
        "role": "batter",
        "kind": DecisionKind.TARGETING_SHORTER_BOUNDARY,
        "actor_id": "bat1",
        "actor_name": "V Kohli",
        "title": "Targets shorter boundary",
        "evidence": ("Zone: Cover (outer)",),
        "extracted_tags": {"zone": "Cover", "aggressive": "true"},
    }
    base.update(overrides)
    return DetectedDecision(**base)  # type: ignore[arg-type]


def test_enforces_min_historical_sample_30_strictly_at_29_vs_30() -> None:
    dec_cfg = _dec_cfg()
    score_cfg = _score_cfg()
    sit = _base_situation()
    dec = _decision()

    # Sub-30 samples (n=29) must return INSUFFICIENT regardless of strong rates.
    hist_29 = HistoricalFeatureTables(
        match_id="1535465",
        cutoff_date="2026-05-31",
        min_sample_size=30,
        data_source="cricsheet_ipl_json",
        batter_vs_bowler={
            ("bat1", "bwl1"): HistoricalMatchupStat(
                batter_id="bat1",
                batter_name="V Kohli",
                bowler_id="bwl1",
                bowler_name="Rashid Khan",
                bowler_type="spin",
                stat=HistoricalBatterStat(
                    sample_size=29,
                    sample_unit="balls_faced",
                    data_source="cricsheet_ipl_json",
                    balls_faced=29,
                    runs=55,
                    dismissals=0,
                    strike_rate=189.66,
                    average=None,
                    dot_pct=20.0,
                    rotation_pct=45.0,
                    boundary_pct=34.0,
                ),
            )
        },
        bowler_phases={
            ("bwl1", "middle"): HistoricalBowlerStat(
                sample_size=29,
                sample_unit="legal_balls",
                data_source="cricsheet_ipl_json",
                legal_balls=29,
                runs_conceded=22,
                wickets=3,
                economy=4.55,
                bowling_strike_rate=9.67,
                dot_pct=55.0,
                boundary_pct=3.4,
            )
        },
    )

    assess_29 = score_decision_factors(
        dec, sit, decision_cfg=dec_cfg, scoring_cfg=score_cfg, historical=hist_29
    )
    by_key_29 = {f.factor_key: f for f in assess_29.factors}
    assert tuple(f.factor_key for f in assess_29.factors) == ALL_FACTOR_KEYS

    assert by_key_29["batter_matchup_and_profile"].stance == FactorStance.INSUFFICIENT
    assert by_key_29["batter_matchup_and_profile"].sample_size == 29
    assert by_key_29["batter_matchup_and_profile"].sample_unit == "balls_faced"
    assert by_key_29["batter_matchup_and_profile"].min_sample_required == 30

    assert by_key_29["bowler_effectiveness"].stance == FactorStance.INSUFFICIENT
    assert by_key_29["bowler_effectiveness"].sample_size == 29
    assert by_key_29["bowler_effectiveness"].sample_unit == "legal_balls"
    assert by_key_29["bowler_effectiveness"].min_sample_required == 30

    # At exactly n=30, statistical scoring activates deterministically.
    hist_30 = HistoricalFeatureTables(
        match_id="1535465",
        cutoff_date="2026-05-31",
        min_sample_size=30,
        data_source="cricsheet_ipl_json",
        batter_vs_bowler={
            ("bat1", "bwl1"): HistoricalMatchupStat(
                batter_id="bat1",
                batter_name="V Kohli",
                bowler_id="bwl1",
                bowler_name="Rashid Khan",
                bowler_type="spin",
                stat=HistoricalBatterStat(
                    sample_size=30,
                    sample_unit="balls_faced",
                    data_source="cricsheet_ipl_json",
                    balls_faced=30,
                    runs=56,
                    dismissals=0,
                    strike_rate=186.67,
                    average=None,
                    dot_pct=20.0,
                    rotation_pct=46.67,
                    boundary_pct=33.33,
                ),
            )
        },
        bowler_phases={
            ("bwl1", "middle"): HistoricalBowlerStat(
                sample_size=30,
                sample_unit="legal_balls",
                data_source="cricsheet_ipl_json",
                legal_balls=30,
                runs_conceded=22,
                wickets=3,
                economy=4.4,
                bowling_strike_rate=10.0,
                dot_pct=56.67,
                boundary_pct=3.33,
            )
        },
    )

    assess_30 = score_decision_factors(
        dec, sit, decision_cfg=dec_cfg, scoring_cfg=score_cfg, historical=hist_30
    )
    by_key_30 = {f.factor_key: f for f in assess_30.factors}

    assert by_key_30["batter_matchup_and_profile"].stance == FactorStance.SUPPORTS
    assert by_key_30["batter_matchup_and_profile"].sample_size == 30
    assert by_key_30["bowler_effectiveness"].stance == FactorStance.OPPOSES
    assert by_key_30["bowler_effectiveness"].sample_size == 30


def test_observed_facts_scored_without_sample_threshold_and_fielding_unfabricated() -> None:
    dec_cfg = _dec_cfg()
    score_cfg = _score_cfg()

    # Shorter square boundary (71m Cover) -> SUPPORTS without any historical sample.
    short_sit = _base_situation(phase="middle", field_cue_text=None, decision_zone="Cover")
    short_dec = _decision(extracted_tags={"zone": "Cover", "aggressive": "true"})
    assess_short = score_decision_factors(
        short_dec, short_sit, decision_cfg=dec_cfg, scoring_cfg=score_cfg
    )
    factors = {f.factor_key: f for f in assess_short.factors}

    assert factors["boundary_dimensions"].is_historical is False
    assert factors["boundary_dimensions"].sample_size is None
    assert factors["boundary_dimensions"].min_sample_required is None
    assert factors["boundary_dimensions"].stance == FactorStance.SUPPORTS

    # Middle overs with NO commentary field cue -> INSUFFICIENT (never fabricate gaps)
    assert factors["available_fielding_gaps"].stance == FactorStance.INSUFFICIENT
    assert factors["match_pressure"].stance == FactorStance.SUPPORTS
    assert factors["previous_deliveries"].stance == FactorStance.SUPPORTS
    assert factors["required_run_rate"].stance == FactorStance.SUPPORTS
    assert factors["score_and_wickets"].stance == FactorStance.SUPPORTS
    assert factors["pitch_weather_dew"].stance == FactorStance.SUPPORTS

    # Straight boundary (75m Long-on) -> OPPOSES; powerplay -> gap rule SUPPORTS
    long_sit = _base_situation(phase="powerplay", over_no=2, decision_zone="Long-on")
    long_dec = _decision(over_no=2, extracted_tags={"zone": "Long-on", "aggressive": "true"})
    assess_long = score_decision_factors(
        long_dec, long_sit, decision_cfg=dec_cfg, scoring_cfg=score_cfg
    )
    long_map = {f.factor_key: f for f in assess_long.factors}
    assert long_map["boundary_dimensions"].stance == FactorStance.OPPOSES
    assert long_map["available_fielding_gaps"].stance == FactorStance.SUPPORTS


def test_real_ipl_2026_final_scoring_sample_enforcement_and_no_future_leakage() -> None:
    s = Settings()
    loaded = load_match_file(s.match_file)
    zones = load_field_zones(s.config_dir)
    style_rules = load_conditions_config(s.config_dir)
    dec_cfg = load_decision_config(s.config_dir)
    score_cfg = load_decision_scoring_config(s.config_dir)
    pitch_defaults = load_pitch_defaults(s.config_dir)
    features_path = REPO_ROOT / "ml" / "data" / "features_1535465.json"
    historical = load_historical_features(features_path)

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
                is_four=ev.is_boundary and ev.runs_bat == 4,
                is_six=ev.is_boundary and ev.runs_bat == 6,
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
    pitch_dew = PitchDewContext(
        pitch_summary=pitch_defaults.appearance,
        expected_pace=pitch_defaults.expected_pace,
        expected_spin=pitch_defaults.expected_spin,
        dew_category="Unavailable",
    )

    all_decisions = detect_decisions(inputs, meta, dec_cfg)
    assessments = score_match_decisions(
        all_decisions,
        inputs,
        meta,
        decision_cfg=dec_cfg,
        scoring_cfg=score_cfg,
        historical=historical,
        pitch_dew=pitch_dew,
    )
    assert len(assessments) == len(all_decisions)

    stance_totals: Counter[FactorStance] = Counter()
    for a in assessments:
        assert len(a.factors) == 11
        for f in a.factors:
            stance_totals[f.stance] += 1
            if f.is_historical and f.stance in (FactorStance.SUPPORTS, FactorStance.OPPOSES):
                assert f.sample_size is not None and f.sample_size >= 30
                assert f.sample_unit in ("balls_faced", "legal_balls")

    assert stance_totals[FactorStance.SUPPORTS] > 0
    assert stance_totals[FactorStance.OPPOSES] > 0
    assert stance_totals[FactorStance.NEUTRAL] > 0
    assert stance_totals[FactorStance.INSUFFICIENT] > 0

    # Zero future leakage: prefix [1..124] assessments match prefix slice of full assessments.
    prefix_decisions = detect_decisions(inputs[:124], meta, dec_cfg)
    prefix_assessments = score_match_decisions(
        prefix_decisions,
        inputs[:124],
        meta,
        decision_cfg=dec_cfg,
        scoring_cfg=score_cfg,
        historical=historical,
        pitch_dew=pitch_dew,
    )
    assert prefix_assessments == tuple(a for a in assessments if a.seq <= 124)

    # Also verify pre-decision snapshot never leaks outcome of its own ball.
    _, sit_map = reconstruct_pre_decision_situations(inputs, meta, scoring_cfg=score_cfg)
    assert sit_map[1].runs == 0 and sit_map[1].legal_balls_bowled == 0
