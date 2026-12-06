"""Deterministic historical feature table extraction for GameSense A1.

Builds strictly pre-cutoff (``date < cutoff_date``) Cricsheet IPL feature tables
for a target match without predictive ML models or fabricated delivery/shot fields.
"""

from __future__ import annotations

import argparse
import io
import json
import urllib.request
import zipfile
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import yaml

DEFAULT_CUTOFF_DATE = "2026-05-31"
DEFAULT_DATA_SOURCE = "cricsheet_ipl_json"
DEFAULT_ZIP_URL = "https://cricsheet.org/downloads/ipl_json.zip"
SCHEMA_VERSION = "a1_features_v1"

NON_BOWLER_WICKET_KINDS = frozenset(
    {
        "run out",
        "retired hurt",
        "retired out",
        "obstructing the field",
        "handled the ball",
        "timed out",
        "retired not out",
    }
)
NON_DISMISSAL_KINDS = frozenset({"retired hurt", "retired not out"})


@dataclass(frozen=True, slots=True)
class PhaseSpec:
    """Inclusive 1-based over boundaries for a match phase."""

    name: str
    first_over: int
    last_over: int


@dataclass(frozen=True, slots=True)
class TargetPlayer:
    """Metadata for a player appearing in the target match."""

    player_id: str
    name: str
    full_name: str
    team: str
    role: str
    bats: str
    bowls: str | None
    bowler_type: str


@dataclass(frozen=True, slots=True)
class TargetContext:
    """All config & metadata required to build historical feature tables."""

    match_id: str
    cutoff_date: date
    min_sample_size: int
    phases: tuple[PhaseSpec, ...]
    pace_words: tuple[str, ...]
    spin_words: tuple[str, ...]
    venue_names: frozenset[str]
    bowling_styles_by_id: dict[str, str]
    target_players: dict[str, TargetPlayer]
    data_source: str = DEFAULT_DATA_SOURCE


def _load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        loaded = yaml.safe_load(handle)
    if not isinstance(loaded, dict):
        raise ValueError(f"Expected mapping in {path}")
    return loaded


def classify_bowler_type(
    style: str | None,
    pace_words: Sequence[str],
    spin_words: Sequence[str],
) -> str:
    """Classify a bowling style description into pace, spin, or unknown."""
    if not style:
        return "unknown"
    lowered = style.lower()
    if any(word.lower() in lowered for word in spin_words):
        return "spin"
    if any(word.lower() in lowered for word in pace_words):
        return "pace"
    return "unknown"


def _team_by_player(match_data: Mapping[str, Any]) -> dict[str, str]:
    out: dict[str, str] = {}
    players_map = match_data.get("info", {}).get("players", {})
    if isinstance(players_map, Mapping):
        for team, names in players_map.items():
            if isinstance(names, Sequence):
                for name in names:
                    out[str(name)] = str(team)
    return out


def load_target_context(
    *,
    repo_root: Path,
    match_id: str = "1535465",
    cutoff_date: str = DEFAULT_CUTOFF_DATE,
    data_source: str = DEFAULT_DATA_SOURCE,
) -> TargetContext:
    """Load config files, player rosters, styles, and venue aliases from the repo."""
    phases_doc = _load_yaml(repo_root / "config" / "phases.yaml")
    t20_phases = phases_doc["formats"]["T20"]["phases"]
    phases = tuple(
        PhaseSpec(
            name=str(item["name"]),
            first_over=int(item["first_over"]),
            last_over=int(item["last_over"]),
        )
        for item in t20_phases
    )

    conditions_doc = _load_yaml(repo_root / "config" / "conditions.yaml")
    pace_words = tuple(str(w) for w in conditions_doc["pace_words"])
    spin_words = tuple(str(w) for w in conditions_doc["spin_words"])

    explainer_doc = _load_yaml(repo_root / "config" / "decision_explainer.yaml")
    min_sample_size = int(explainer_doc["min_historical_sample"])

    venue_doc = _load_yaml(repo_root / "backend" / "data" / "venues" / f"{match_id}.yaml")
    venue_names = frozenset(str(v) for v in venue_doc.get("history", {}).get("names", []))

    styles_doc = _load_yaml(repo_root / "backend" / "data" / "players" / "bowling_styles.yaml")
    bowling_styles_by_id: dict[str, str] = {}
    for pid, meta in styles_doc.get("bowlers", {}).items():
        if isinstance(meta, Mapping) and meta.get("bowls"):
            bowling_styles_by_id[str(pid)] = str(meta["bowls"])

    match_fixture_path = (
        repo_root / "backend" / "tests" / "fixtures" / "cricsheet" / f"{match_id}.json"
    )
    with match_fixture_path.open("r", encoding="utf-8") as handle:
        match_data = json.load(handle)

    registry_people: dict[str, str] = {
        str(k): str(v)
        for k, v in match_data.get("info", {}).get("registry", {}).get("people", {}).items()
    }
    team_map = _team_by_player(match_data)

    players_doc = _load_yaml(repo_root / "backend" / "data" / "players" / f"{match_id}.yaml")
    target_players: dict[str, TargetPlayer] = {}
    for name, meta in players_doc.get("players", {}).items():
        pid = registry_people.get(str(name), f"name:{name}")
        bowls = str(meta["bowls"]) if meta.get("bowls") else bowling_styles_by_id.get(pid)
        if bowls and pid not in bowling_styles_by_id:
            bowling_styles_by_id[pid] = bowls
        target_players[pid] = TargetPlayer(
            player_id=pid,
            name=str(name),
            full_name=str(meta.get("full_name", name)),
            team=team_map.get(str(name), ""),
            role=str(meta.get("role", "unknown")),
            bats=str(meta.get("bats", "unknown")),
            bowls=bowls,
            bowler_type=classify_bowler_type(bowls, pace_words, spin_words),
        )

    return TargetContext(
        match_id=match_id,
        cutoff_date=date.fromisoformat(cutoff_date),
        min_sample_size=min_sample_size,
        phases=phases,
        pace_words=pace_words,
        spin_words=spin_words,
        venue_names=venue_names,
        bowling_styles_by_id=bowling_styles_by_id,
        target_players=target_players,
        data_source=data_source,
    )


def _round_rate(numerator: float, denominator: int, factor: float = 1.0) -> float | None:
    if denominator <= 0:
        return None
    return round((numerator * factor) / denominator, 2)


def _phase_for_over(zero_based_over: int, phases: Sequence[PhaseSpec]) -> str | None:
    one_based = zero_based_over + 1
    for phase in phases:
        if phase.first_over <= one_based <= phase.last_over:
            return phase.name
    return None


@dataclass(slots=True)
class _BatterAcc:
    balls_faced: int = 0
    runs: int = 0
    dismissals: int = 0
    fours: int = 0
    sixes: int = 0
    dots: int = 0
    rotations: int = 0
    innings_keys: set[tuple[str, int]] = field(default_factory=set)

    def add_delivery(
        self,
        *,
        match_id: str,
        innings_idx: int,
        bat_runs: int,
        is_wide: bool,
        non_boundary: bool,
    ) -> None:
        self.innings_keys.add((match_id, innings_idx))
        if is_wide:
            return
        self.balls_faced += 1
        self.runs += bat_runs
        if bat_runs == 0:
            self.dots += 1
        elif bat_runs in (1, 2, 3):
            self.rotations += 1
        elif bat_runs == 4 and not non_boundary:
            self.fours += 1
        elif bat_runs == 6 and not non_boundary:
            self.sixes += 1

    def to_dict(
        self,
        *,
        min_sample_size: int,
        data_source: str,
        include_innings: bool = False,
    ) -> dict[str, Any]:
        boundaries = self.fours + self.sixes
        payload: dict[str, Any] = {
            "sample_size": self.balls_faced,
            "sample_unit": "balls_faced",
            "meets_min_sample": self.balls_faced >= min_sample_size,
            "data_source": data_source,
            "balls_faced": self.balls_faced,
            "runs": self.runs,
            "dismissals": self.dismissals,
            "strike_rate": _round_rate(self.runs, self.balls_faced, 100.0),
            "average": _round_rate(self.runs, self.dismissals, 1.0),
            "dot_balls": self.dots,
            "dot_pct": _round_rate(self.dots, self.balls_faced, 100.0),
            "rotation_balls": self.rotations,
            "rotation_pct": _round_rate(self.rotations, self.balls_faced, 100.0),
            "boundary_balls": boundaries,
            "fours": self.fours,
            "sixes": self.sixes,
            "boundary_pct": _round_rate(boundaries, self.balls_faced, 100.0),
            "four_pct": _round_rate(self.fours, self.balls_faced, 100.0),
            "six_pct": _round_rate(self.sixes, self.balls_faced, 100.0),
        }
        if include_innings:
            payload["innings_batted"] = len(self.innings_keys)
        return payload


@dataclass(slots=True)
class _BowlerAcc:
    legal_balls: int = 0
    wides: int = 0
    noballs: int = 0
    runs_conceded: int = 0
    wickets: int = 0
    dots: int = 0
    fours_conceded: int = 0
    sixes_conceded: int = 0
    matches: set[str] = field(default_factory=set)

    def add_delivery(
        self,
        *,
        match_id: str,
        bat_runs: int,
        wide_runs: int,
        noball_runs: int,
        non_boundary: bool,
        bowler_wickets: int,
    ) -> None:
        self.matches.add(match_id)
        is_legal = wide_runs == 0 and noball_runs == 0
        conceded = bat_runs + wide_runs + noball_runs
        self.runs_conceded += conceded
        if wide_runs > 0:
            self.wides += 1
        if noball_runs > 0:
            self.noballs += 1
        if is_legal:
            self.legal_balls += 1
            if conceded == 0:
                self.dots += 1
        if bat_runs == 4 and not non_boundary:
            self.fours_conceded += 1
        elif bat_runs == 6 and not non_boundary:
            self.sixes_conceded += 1
        self.wickets += bowler_wickets

    def to_dict(
        self,
        *,
        min_sample_size: int,
        data_source: str,
        include_matches: bool = False,
    ) -> dict[str, Any]:
        boundaries = self.fours_conceded + self.sixes_conceded
        payload: dict[str, Any] = {
            "sample_size": self.legal_balls,
            "sample_unit": "legal_balls",
            "meets_min_sample": self.legal_balls >= min_sample_size,
            "data_source": data_source,
            "legal_balls": self.legal_balls,
            "wides": self.wides,
            "noballs": self.noballs,
            "runs_conceded": self.runs_conceded,
            "wickets": self.wickets,
            "economy": _round_rate(self.runs_conceded, self.legal_balls, 6.0),
            "bowling_strike_rate": _round_rate(self.legal_balls, self.wickets, 1.0),
            "bowling_average": _round_rate(self.runs_conceded, self.wickets, 1.0),
            "dot_balls": self.dots,
            "dot_pct": _round_rate(self.dots, self.legal_balls, 100.0),
            "boundary_balls": boundaries,
            "fours_conceded": self.fours_conceded,
            "sixes_conceded": self.sixes_conceded,
            "boundary_pct": _round_rate(boundaries, self.legal_balls, 100.0),
        }
        if include_matches:
            payload["matches_bowled"] = len(self.matches)
        return payload


@dataclass(slots=True)
class _VenuePhaseAcc:
    innings_seen: set[tuple[str, int]] = field(default_factory=set)
    runs: int = 0
    wickets: int = 0
    legal_balls: int = 0

    def to_dict(self, *, min_sample_size: int, data_source: str) -> dict[str, Any]:
        innings_count = len(self.innings_seen)
        return {
            "sample_size": self.legal_balls,
            "sample_unit": "legal_balls",
            "meets_min_sample": self.legal_balls >= min_sample_size,
            "data_source": data_source,
            "innings_samples": innings_count,
            "legal_balls": self.legal_balls,
            "runs_avg": _round_rate(self.runs, innings_count, 1.0),
            "wickets_avg": _round_rate(self.wickets, innings_count, 1.0),
            "run_rate": _round_rate(self.runs, self.legal_balls, 6.0),
        }


@dataclass(slots=True)
class _VenueAcc:
    total_matches: int = 0
    batting_first_wins: int = 0
    chasing_wins: int = 0
    ties: int = 0
    no_results: int = 0
    rain_affected: int = 0
    seasons: list[str] = field(default_factory=list)
    score_matches: int = 0
    first_innings_runs_total: int = 0
    second_innings_runs_total: int = 0
    highest_chase: dict[str, Any] | None = None
    phase_acc: dict[str, _VenuePhaseAcc] = field(default_factory=dict)
    bowler_type_acc: dict[str, _BowlerAcc] = field(
        default_factory=lambda: {
            "pace": _BowlerAcc(),
            "spin": _BowlerAcc(),
            "unknown": _BowlerAcc(),
        }
    )

    def ensure_phases(self, phases: Sequence[PhaseSpec]) -> None:
        if not self.phase_acc:
            for spec in phases:
                self.phase_acc[spec.name] = _VenuePhaseAcc()


def _parse_match_date(match_data: Mapping[str, Any]) -> date | None:
    dates = match_data.get("info", {}).get("dates", [])
    if not isinstance(dates, Sequence) or not dates:
        return None
    try:
        return date.fromisoformat(str(dates[0]))
    except ValueError:
        return None


def _player_id(registry: Mapping[str, str], name: str) -> str:
    return registry.get(name) or f"name:{name}"


def _innings_summary(inn: Mapping[str, Any]) -> tuple[int, int]:
    total_runs = 0
    wickets = 0
    for over in inn.get("overs", []):
        for delivery in over.get("deliveries", []):
            total_runs += int(delivery.get("runs", {}).get("total", 0))
            for wicket in delivery.get("wickets", []):
                if str(wicket.get("kind", "")) not in NON_DISMISSAL_KINDS:
                    wickets += 1
    return total_runs, wickets


def _is_reduced_match(
    match_data: Mapping[str, Any], non_super_innings: Sequence[Mapping[str, Any]]
) -> bool:
    scheduled = int(match_data.get("info", {}).get("overs") or 20)
    for inn in non_super_innings:
        target = inn.get("target")
        if isinstance(target, Mapping):
            target_overs = target.get("overs")
            if target_overs is not None and float(target_overs) < scheduled:
                return True
    return False


def build_feature_tables(
    matches: Iterable[tuple[str, dict[str, Any]]],
    ctx: TargetContext,
) -> dict[str, Any]:
    """Aggregate pre-cutoff historical feature tables from Cricsheet match records."""
    phase_names = [spec.name for spec in ctx.phases]

    bvb_acc: dict[tuple[str, str], _BatterAcc] = {}
    bat_vs_type: dict[str, dict[str, _BatterAcc]] = {
        pid: {"pace": _BatterAcc(), "spin": _BatterAcc(), "unknown": _BatterAcc()}
        for pid in ctx.target_players
    }
    bat_overall: dict[str, _BatterAcc] = {pid: _BatterAcc() for pid in ctx.target_players}
    bat_phases: dict[str, dict[str, _BatterAcc]] = {
        pid: {name: _BatterAcc() for name in phase_names} for pid in ctx.target_players
    }
    bowl_overall: dict[str, _BowlerAcc] = {pid: _BowlerAcc() for pid in ctx.target_players}
    bowl_phases: dict[str, dict[str, _BowlerAcc]] = {
        pid: {name: _BowlerAcc() for name in phase_names} for pid in ctx.target_players
    }
    venue_acc = _VenueAcc()
    venue_acc.ensure_phases(ctx.phases)

    matches_scanned = 0
    matches_included = 0
    included_dates: list[date] = []

    for match_id, match_data in matches:
        matches_scanned += 1
        if match_id == ctx.match_id:
            continue
        played_on = _parse_match_date(match_data)
        if played_on is None or played_on >= ctx.cutoff_date:
            continue

        matches_included += 1
        included_dates.append(played_on)

        info = match_data.get("info", {})
        registry = {
            str(k): str(v) for k, v in info.get("registry", {}).get("people", {}).items()
        }
        venue_name = str(info.get("venue", ""))
        at_venue = venue_name in ctx.venue_names

        non_super_innings = [
            inn for inn in match_data.get("innings", []) if not inn.get("super_over", False)
        ]

        if at_venue:
            venue_acc.total_matches += 1
            season = info.get("season")
            if season is not None:
                venue_acc.seasons.append(str(season))
            outcome = info.get("outcome", {})
            winner = outcome.get("winner")
            result = str(outcome.get("result", ""))
            is_tie = result == "tie"
            method = outcome.get("method")
            reduced = _is_reduced_match(match_data, non_super_innings)
            if is_tie:
                venue_acc.ties += 1
            elif winner is None:
                venue_acc.no_results += 1
            else:
                by = outcome.get("by", {})
                if isinstance(by, Mapping) and "runs" in by:
                    venue_acc.batting_first_wins += 1
                elif isinstance(by, Mapping) and "wickets" in by:
                    venue_acc.chasing_wins += 1
            if winner is not None and (reduced or method is not None):
                venue_acc.rain_affected += 1
            if (
                winner is not None
                and not reduced
                and method is None
                and len(non_super_innings) == 2
            ):
                venue_acc.score_matches += 1
                inn1_runs, _ = _innings_summary(non_super_innings[0])
                inn2_runs, inn2_wkts = _innings_summary(non_super_innings[1])
                venue_acc.first_innings_runs_total += inn1_runs
                venue_acc.second_innings_runs_total += inn2_runs
                by = outcome.get("by", {})
                if isinstance(by, Mapping) and "wickets" in by and not is_tie:
                    date_str = played_on.isoformat()
                    candidate: dict[str, Any] = {
                        "match_id": match_id,
                        "date": date_str,
                        "team": str(non_super_innings[1].get("team", "")),
                        "opponent": str(non_super_innings[0].get("team", "")),
                        "runs": inn2_runs,
                        "wickets": inn2_wkts,
                    }
                    current = venue_acc.highest_chase
                    if current is None or (inn2_runs, -inn2_wkts, date_str) > (
                        int(current["runs"]),
                        -int(current["wickets"]),
                        str(current["date"]),
                    ):
                        venue_acc.highest_chase = candidate

        for innings_idx, inn in enumerate(non_super_innings):
            for over_obj in inn.get("overs", []):
                zero_based_over = int(over_obj.get("over", 0))
                phase_name = _phase_for_over(zero_based_over, ctx.phases)
                for delivery in over_obj.get("deliveries", []):
                    batter_name = str(delivery.get("batter", ""))
                    bowler_name = str(delivery.get("bowler", ""))
                    batter_id = _player_id(registry, batter_name)
                    bowler_id = _player_id(registry, bowler_name)

                    runs_obj = delivery.get("runs", {})
                    bat_runs = int(runs_obj.get("batter", 0))
                    total_runs = int(runs_obj.get("total", 0))
                    non_boundary = bool(runs_obj.get("non_boundary", False))

                    extras = delivery.get("extras", {})
                    wide_runs = int(extras.get("wides", 0))
                    noball_runs = int(extras.get("noballs", 0))
                    is_wide = wide_runs > 0
                    is_legal = wide_runs == 0 and noball_runs == 0

                    bowler_style = ctx.bowling_styles_by_id.get(bowler_id)
                    bowler_type = classify_bowler_type(
                        bowler_style, ctx.pace_words, ctx.spin_words
                    )

                    wickets = delivery.get("wickets", [])
                    bowler_wickets = sum(
                        1
                        for w in wickets
                        if str(w.get("kind", "")) not in NON_BOWLER_WICKET_KINDS
                    )
                    dismissal_wickets = sum(
                        1 for w in wickets if str(w.get("kind", "")) not in NON_DISMISSAL_KINDS
                    )

                    if at_venue:
                        venue_acc.bowler_type_acc[bowler_type].add_delivery(
                            match_id=match_id,
                            bat_runs=bat_runs,
                            wide_runs=wide_runs,
                            noball_runs=noball_runs,
                            non_boundary=non_boundary,
                            bowler_wickets=bowler_wickets,
                        )
                        if phase_name is not None:
                            p_acc = venue_acc.phase_acc[phase_name]
                            p_acc.innings_seen.add((match_id, innings_idx))
                            p_acc.runs += total_runs
                            p_acc.wickets += dismissal_wickets
                            if is_legal:
                                p_acc.legal_balls += 1

                    # Credit dismissals to any dismissed target batter (incl. non-striker)
                    for w in wickets:
                        kind = str(w.get("kind", ""))
                        if kind in NON_DISMISSAL_KINDS:
                            continue
                        out_name = str(w.get("player_out", ""))
                        out_id = _player_id(registry, out_name)
                        if out_id in ctx.target_players:
                            bat_overall[out_id].dismissals += 1
                            if phase_name is not None:
                                bat_phases[out_id][phase_name].dismissals += 1
                        if (
                            kind not in NON_BOWLER_WICKET_KINDS
                            and out_id == batter_id
                            and out_id in ctx.target_players
                        ):
                            bat_vs_type[out_id][bowler_type].dismissals += 1
                            if bowler_id in ctx.target_players:
                                pair_key = (out_id, bowler_id)
                                bvb_acc.setdefault(pair_key, _BatterAcc()).dismissals += 1

                    if batter_id in ctx.target_players:
                        bat_overall[batter_id].add_delivery(
                            match_id=match_id,
                            innings_idx=innings_idx,
                            bat_runs=bat_runs,
                            is_wide=is_wide,
                            non_boundary=non_boundary,
                        )
                        if phase_name is not None:
                            bat_phases[batter_id][phase_name].add_delivery(
                                match_id=match_id,
                                innings_idx=innings_idx,
                                bat_runs=bat_runs,
                                is_wide=is_wide,
                                non_boundary=non_boundary,
                            )
                        bat_vs_type[batter_id][bowler_type].add_delivery(
                            match_id=match_id,
                            innings_idx=innings_idx,
                            bat_runs=bat_runs,
                            is_wide=is_wide,
                            non_boundary=non_boundary,
                        )
                        if bowler_id in ctx.target_players:
                            bvb_acc.setdefault((batter_id, bowler_id), _BatterAcc()).add_delivery(
                                match_id=match_id,
                                innings_idx=innings_idx,
                                bat_runs=bat_runs,
                                is_wide=is_wide,
                                non_boundary=non_boundary,
                            )

                    if bowler_id in ctx.target_players:
                        bowl_overall[bowler_id].add_delivery(
                            match_id=match_id,
                            bat_runs=bat_runs,
                            wide_runs=wide_runs,
                            noball_runs=noball_runs,
                            non_boundary=non_boundary,
                            bowler_wickets=bowler_wickets,
                        )
                        if phase_name is not None:
                            bowl_phases[bowler_id][phase_name].add_delivery(
                                match_id=match_id,
                                bat_runs=bat_runs,
                                wide_runs=wide_runs,
                                noball_runs=noball_runs,
                                non_boundary=non_boundary,
                                bowler_wickets=bowler_wickets,
                            )

    min_n = ctx.min_sample_size
    src = ctx.data_source

    players_out = {
        pid: {
            "player_id": p.player_id,
            "name": p.name,
            "full_name": p.full_name,
            "team": p.team,
            "role": p.role,
            "bats": p.bats,
            "bowls": p.bowls,
            "bowler_type": p.bowler_type,
        }
        for pid, p in sorted(ctx.target_players.items(), key=lambda kv: kv[1].name)
    }

    bvb_out: dict[str, Any] = {}
    for (bat_id, bowl_id), acc in sorted(bvb_acc.items()):
        if acc.balls_faced == 0 and acc.dismissals == 0:
            continue
        batter = ctx.target_players[bat_id]
        bowler = ctx.target_players[bowl_id]
        key = f"{bat_id}__vs__{bowl_id}"
        bvb_out[key] = {
            "batter_id": bat_id,
            "batter_name": batter.name,
            "bowler_id": bowl_id,
            "bowler_name": bowler.name,
            "bowler_type": bowler.bowler_type,
            **acc.to_dict(min_sample_size=min_n, data_source=src),
        }

    bat_vs_type_out = {
        pid: {
            btype: acc.to_dict(min_sample_size=min_n, data_source=src)
            for btype, acc in type_map.items()
        }
        for pid, type_map in bat_vs_type.items()
    }

    bat_patterns_out = {
        pid: {
            "overall": bat_overall[pid].to_dict(
                min_sample_size=min_n, data_source=src, include_innings=True
            ),
            "phases": {
                pname: pacc.to_dict(
                    min_sample_size=min_n, data_source=src, include_innings=True
                )
                for pname, pacc in bat_phases[pid].items()
            },
        }
        for pid in ctx.target_players
    }

    bowl_patterns_out = {
        pid: {
            "bowler_type": ctx.target_players[pid].bowler_type,
            "overall": bowl_overall[pid].to_dict(
                min_sample_size=min_n, data_source=src, include_matches=True
            ),
            "phases": {
                pname: pacc.to_dict(min_sample_size=min_n, data_source=src)
                for pname, pacc in bowl_phases[pid].items()
            },
        }
        for pid in ctx.target_players
    }

    decided = venue_acc.batting_first_wins + venue_acc.chasing_wins
    venue_out = {
        "venue_names": sorted(ctx.venue_names),
        "matches": {
            "sample_size": venue_acc.total_matches,
            "sample_unit": "matches",
            "meets_min_sample": venue_acc.total_matches >= min_n,
            "data_source": src,
            "total": venue_acc.total_matches,
            "decided": decided,
            "batting_first_wins": venue_acc.batting_first_wins,
            "chasing_wins": venue_acc.chasing_wins,
            "batting_first_win_pct": _round_rate(venue_acc.batting_first_wins, decided, 100.0),
            "chasing_win_pct": _round_rate(venue_acc.chasing_wins, decided, 100.0),
            "ties": venue_acc.ties,
            "no_results": venue_acc.no_results,
            "rain_affected": venue_acc.rain_affected,
            "first_season": min(venue_acc.seasons) if venue_acc.seasons else None,
            "last_season": max(venue_acc.seasons) if venue_acc.seasons else None,
        },
        "innings_scores": {
            "sample_size": venue_acc.score_matches,
            "sample_unit": "completed_non_reduced_matches",
            "meets_min_sample": venue_acc.score_matches >= min_n,
            "data_source": src,
            "first_innings_avg": _round_rate(
                venue_acc.first_innings_runs_total, venue_acc.score_matches
            ),
            "second_innings_avg": _round_rate(
                venue_acc.second_innings_runs_total, venue_acc.score_matches
            ),
            "highest_chase": venue_acc.highest_chase,
        },
        "phases": {
            pname: pacc.to_dict(min_sample_size=min_n, data_source=src)
            for pname, pacc in venue_acc.phase_acc.items()
        },
        "bowling_type": {
            btype: acc.to_dict(min_sample_size=min_n, data_source=src)
            for btype, acc in venue_acc.bowler_type_acc.items()
        },
    }

    unavailable_out = {
        "shot_effectiveness_by_direction": {
            "available": False,
            "sample_size": 0,
            "sample_unit": "shots_with_direction",
            "meets_min_sample": False,
            "data_source": src,
            "reason": (
                "Cricsheet IPL JSON records omit shot types and wagon-wheel/shot directions; "
                "historical shot-direction effectiveness cannot be computed without fabrication."
            ),
        },
        "delivery_line_length_effectiveness": {
            "available": False,
            "sample_size": 0,
            "sample_unit": "deliveries_with_tracking",
            "meets_min_sample": False,
            "data_source": src,
            "reason": (
                "Cricsheet IPL JSON records omit ball-tracking coordinates, delivery line, "
                "length, and release speed; historical line/length effectiveness cannot be "
                "computed without fabrication."
            ),
        },
    }

    return {
        "schema_version": SCHEMA_VERSION,
        "match_id": ctx.match_id,
        "cutoff_date": ctx.cutoff_date.isoformat(),
        "min_sample_size": min_n,
        "data_source": src,
        "matches_scanned": matches_scanned,
        "matches_included": matches_included,
        "date_range": {
            "first_date": min(included_dates).isoformat() if included_dates else None,
            "last_date": max(included_dates).isoformat() if included_dates else None,
        },
        "players": players_out,
        "batter_vs_bowler": bvb_out,
        "batter_vs_bowling_type": bat_vs_type_out,
        "batter_scoring_patterns": bat_patterns_out,
        "bowler_phase_effectiveness": bowl_patterns_out,
        "venue_performance": venue_out,
        "unavailable_dimensions": unavailable_out,
    }


def iter_cricsheet_dir(directory: Path) -> Iterable[tuple[str, dict[str, Any]]]:
    """Yield (match_id, parsed_json) from a directory of Cricsheet JSON files."""
    for path in sorted(directory.glob("*.json")):
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
        if isinstance(data, dict):
            yield path.stem, data


def iter_cricsheet_zip_bytes(raw_zip: bytes) -> Iterable[tuple[str, dict[str, Any]]]:
    """Yield (match_id, parsed_json) from Cricsheet archive bytes."""
    with zipfile.ZipFile(io.BytesIO(raw_zip)) as zf:
        for name in sorted(zf.namelist()):
            if not name.endswith(".json"):
                continue
            with zf.open(name) as handle:
                data = json.load(handle)
            if isinstance(data, dict):
                yield Path(name).stem, data


def write_feature_tables(payload: Mapping[str, Any], output_path: Path) -> None:
    """Serialize feature tables deterministically to JSON."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, indent=2, sort_keys=False)
        handle.write("\n")


def _default_repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build pre-cutoff A1 historical feature tables from Cricsheet IPL JSON."
    )
    parser.add_argument("--match-id", default="1535465", help="Target match ID.")
    parser.add_argument(
        "--cutoff-date",
        default=DEFAULT_CUTOFF_DATE,
        help="Strict ISO cutoff date (matches >= cutoff are excluded).",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=_default_repo_root(),
        help="Repository root containing config/ and backend/data/.",
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--zip-url", help="URL to Cricsheet JSON zip archive.")
    source.add_argument("--zip-path", type=Path, help="Local path to Cricsheet JSON zip.")
    source.add_argument("--input-dir", type=Path, help="Local directory of Cricsheet JSONs.")
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Output JSON file path.",
    )
    args = parser.parse_args(argv)

    ctx = load_target_context(
        repo_root=args.repo_root,
        match_id=args.match_id,
        cutoff_date=args.cutoff_date,
    )

    if args.input_dir is not None:
        matches = iter_cricsheet_dir(args.input_dir)
    elif args.zip_path is not None:
        matches = iter_cricsheet_zip_bytes(args.zip_path.read_bytes())
    else:
        with urllib.request.urlopen(args.zip_url, timeout=60) as resp:
            matches = iter_cricsheet_zip_bytes(resp.read())

    payload = build_feature_tables(matches, ctx)
    write_feature_tables(payload, args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
