"""Cricsheet JSON (format 1.x) -> ``MatchRecord`` + canonical ``BallEvent`` list.

The only module that reads Cricsheet field names. Ids are deterministic UUIDv5 values,
so loading the same file twice yields identical events (needed for idempotent replay).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5

from cricinsights.application.dto.ball_event import BallEvent
from cricinsights.application.dto.match_record import ImpactSub, InningsPlan, MatchRecord
from cricinsights.domain.models.ball import Extras
from cricinsights.domain.models.match import (
    LineupEntry,
    Match,
    MatchFormat,
    MatchStatus,
    Team,
    TeamSheet,
    Toss,
    TossDecision,
)
from cricinsights.domain.models.player import Player
from cricinsights.domain.models.venue import Venue

PROVIDER = "cricsheet"
_NAMESPACE = uuid5(NAMESPACE_URL, "https://cricsheet.org/")
# Cricsheet gives only the match date. Noon UTC keeps the same calendar date in
# every timezone from UTC-11 to UTC+11; the UI is told the time is unknown.
_DATE_ONLY_TIME = time(12, 0, tzinfo=UTC)
# Synthetic spacing between deliveries for occurred_at (Cricsheet has no ball times).
_SECONDS_PER_DELIVERY = 40


class CricsheetFormatError(ValueError):
    """The file is not a supported Cricsheet match."""


@dataclass(frozen=True, slots=True)
class LoadedMatch:
    record: MatchRecord
    events: tuple[BallEvent, ...]


def load_match_file(path: Path) -> LoadedMatch:
    data = json.loads(path.read_text(encoding="utf-8"))
    return parse_match(data, match_key=path.stem)


def parse_match(data: dict[str, Any], match_key: str) -> LoadedMatch:
    info = data["info"]
    if info.get("match_type") != "T20":
        raise CricsheetFormatError(f"only T20 matches are supported, got {info.get('match_type')}")
    match_id = _uuid("match", match_key)
    people: dict[str, str] = info.get("registry", {}).get("people", {})

    def person_id(name: str) -> str:
        key = people.get(name)
        return str(_uuid("person", key if key else f"name:{name}"))

    team_names: list[str] = info["teams"]
    team_ids = {name: str(_uuid("team", name)) for name in team_names}
    sheets = [
        TeamSheet(
            Team(team_ids[name], name, _short_name(name)),
            tuple(
                LineupEntry(Player(person_id(p), p), batting_order=i)
                for i, p in enumerate(info["players"][name], start=1)
            ),
        )
        for name in team_names
    ]

    start = datetime.combine(datetime.fromisoformat(info["dates"][0]).date(), _DATE_ONLY_TIME)
    toss = None
    if "toss" in info:
        toss = Toss(team_ids[info["toss"]["winner"]], TossDecision(info["toss"]["decision"]))
    venue_name = info.get("venue", "Unknown venue")
    event = info.get("event", {})
    series = ", ".join(
        str(part) for part in (event.get("name"), event.get("stage")) if part is not None
    )

    match = Match(
        id=str(match_id),
        format=MatchFormat.T20,
        home=sheets[0],
        away=sheets[1],
        venue=Venue(str(_uuid("venue", venue_name)), venue_name, info.get("city")),
        start_time=start,
        status=MatchStatus.COMPLETED,
        toss=toss,
        series_name=series or None,
        umpires=tuple(info.get("officials", {}).get("umpires", [])),
    )

    innings_data = [i for i in data["innings"] if not i.get("super_over")]
    plans: list[InningsPlan] = []
    events: list[BallEvent] = []
    impact_subs: list[ImpactSub] = []
    seq = 0
    first_innings_runs = 0
    for innings_no, innings in enumerate(innings_data, start=1):
        if "penalty_runs" in innings:
            raise CricsheetFormatError("innings-level penalty runs are not supported")
        batting = innings["team"]
        bowling = next(t for t in team_names if t != batting)
        target = innings.get("target", {}).get("runs")
        if target is None and innings_no == 2:
            target = first_innings_runs + 1
        plans.append(InningsPlan(innings_no, team_ids[batting], team_ids[bowling], target))

        for over in innings["overs"]:
            for index, delivery in enumerate(over["deliveries"], start=1):
                seq += 1
                if innings_no == 1:
                    first_innings_runs += delivery["runs"]["total"]
                impact_subs.extend(
                    ImpactSub(
                        team_id=team_ids[r["team"]],
                        player_in_id=person_id(r["in"]),
                        player_out_id=person_id(r["out"]),
                        seq=seq,
                        innings_no=innings_no,
                        over_no=over["over"],
                    )
                    for r in delivery.get("replacements", {}).get("match", [])
                    if r.get("reason") == "impact_player"
                )
                events.append(
                    _ball_event(
                        delivery,
                        match_id=match_id,
                        match_key=match_key,
                        innings_no=innings_no,
                        over_no=over["over"],
                        ball_in_over=index,
                        seq=seq,
                        occurred_at=start + timedelta(seconds=seq * _SECONDS_PER_DELIVERY),
                        person_id=person_id,
                    )
                )

    record = MatchRecord(
        match=match,
        innings=tuple(plans),
        result=_result_text(info.get("outcome", {})),
        start_time_known=False,
        impact_subs=tuple(impact_subs),
    )
    return LoadedMatch(record, tuple(events))


def _ball_event(
    d: dict[str, Any],
    *,
    match_id: UUID,
    match_key: str,
    innings_no: int,
    over_no: int,
    ball_in_over: int,
    seq: int,
    occurred_at: datetime,
    person_id: Callable[[str], str],
) -> BallEvent:
    raw = d.get("extras", {})
    extras = Extras(
        wides=raw.get("wides", 0),
        noballs=raw.get("noballs", 0),
        byes=raw.get("byes", 0),
        legbyes=raw.get("legbyes", 0),
        penalty=raw.get("penalty", 0),
    )
    runs_bat = d["runs"]["batter"]
    wickets = d.get("wickets", [])
    if len(wickets) > 1:
        raise CricsheetFormatError("more than one dismissal on a delivery is not supported")
    wicket = None
    if wickets:
        w = wickets[0]
        wicket = {
            "kind": w["kind"],
            "player_out_id": person_id(w["player_out"]),
            "fielder_ids": [person_id(f["name"]) for f in w.get("fielders", []) if "name" in f],
        }
    provider_event_id = f"{match_key}:{innings_no}:{over_no}.{ball_in_over}"
    return BallEvent.model_validate(
        {
            "event_id": str(uuid5(match_id, provider_event_id)),
            "provider": PROVIDER,
            "provider_event_id": provider_event_id,
            "version": 1,
            "match_id": str(match_id),
            "innings_no": innings_no,
            "seq": seq,
            "over_no": over_no,
            "ball_in_over": ball_in_over,
            "legal_ball": extras.is_legal_delivery,
            "bowler_id": person_id(d["bowler"]),
            "striker_id": person_id(d["batter"]),
            "non_striker_id": person_id(d["non_striker"]),
            "runs_bat": runs_bat,
            "extras_type": extras.primary_type.value,
            "extras_runs": extras.total,
            "extras_detail": {
                "wides": extras.wides,
                "noballs": extras.noballs,
                "byes": extras.byes,
                "legbyes": extras.legbyes,
                "penalty": extras.penalty,
            },
            "is_boundary": runs_bat in (4, 6) and not d["runs"].get("non_boundary", False),
            "wicket": wicket,
            "occurred_at": occurred_at,
            "received_at": occurred_at,
        }
    )


def _uuid(kind: str, key: str) -> UUID:
    return uuid5(_NAMESPACE, f"{kind}:{key}")


def person_id_for(registry_key: str) -> str:
    """The app's player id for a Cricsheet registry key (same as in loaded matches)."""
    return str(_uuid("person", registry_key))


def _short_name(team_name: str) -> str:
    """Initials of a team name: ``Royal Challengers Bengaluru`` -> ``RCB``."""
    words = [w for w in team_name.replace("-", " ").split() if w[0].isalpha()]
    if len(words) == 1:
        return words[0][:3].upper()
    return "".join(w[0] for w in words).upper()


def _result_text(outcome: dict[str, Any]) -> str | None:
    if "winner" in outcome:
        by = outcome.get("by", {})
        if "runs" in by:
            margin = f"{by['runs']} run{'s' if by['runs'] != 1 else ''}"
        elif "wickets" in by:
            margin = f"{by['wickets']} wicket{'s' if by['wickets'] != 1 else ''}"
        else:
            return f"{outcome['winner']} won"
        return f"{outcome['winner']} won by {margin}"
    if outcome.get("result") == "tie":
        return "Match tied"
    if outcome.get("result") == "no result":
        return "No result"
    return None
