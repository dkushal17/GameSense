"""A ground's earlier matches from Cricsheet JSON (A0, ADR 0012).

Kept separate from the replay loader: it reads only what venue history needs and
copes with older files (2008 onwards).
"""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Any

import yaml

from cricinsights.adapters.feeds.replay.cricsheet_loader import person_id_for
from cricinsights.application.dto.venue import Photo, PitchReport, Source, VenueInfo
from cricinsights.domain.models.ball import WicketKind
from cricinsights.domain.venue.history import VenueBall, VenueInnings, VenueMatch


class VenueHistoryError(ValueError):
    """A history file does not fit the format."""


def parse_venue_match(data: dict[str, Any], match_id: str) -> VenueMatch:
    info = data["info"]
    people: dict[str, str] = info.get("registry", {}).get("people", {})

    def pid(name: str) -> str:
        key = people.get(name)
        if key is None:
            raise VenueHistoryError(f"{match_id}: {name} is not in the registry")
        return person_id_for(key)

    innings: list[VenueInnings] = []
    reduced = False
    scheduled = int(info.get("overs") or 20)
    for inn in data.get("innings", []):
        if inn.get("super_over"):
            continue
        target = inn.get("target") or {}
        if target.get("overs") is not None and float(target["overs"]) < scheduled:
            reduced = True
        balls: list[VenueBall] = []
        for over in inn.get("overs", []):
            for d in over["deliveries"]:
                extras = d.get("extras", {})
                kinds = [WicketKind(w["kind"]) for w in d.get("wickets", [])]
                runs_bat = int(d["runs"]["batter"])
                balls.append(
                    VenueBall(
                        over=int(over["over"]),
                        bowler_id=pid(d["bowler"]),
                        runs_bat=runs_bat,
                        wides=int(extras.get("wides", 0)),
                        noballs=int(extras.get("noballs", 0)),
                        byes=int(extras.get("byes", 0)),
                        legbyes=int(extras.get("legbyes", 0)),
                        is_boundary=runs_bat in (4, 6) and not d["runs"].get("non_boundary", False),
                        wicket=kinds[0] if kinds else None,
                    )
                )
        innings.append(VenueInnings(team=inn["team"], balls=tuple(balls)))

    outcome = info.get("outcome", {})
    by = outcome.get("by", {})
    tie = outcome.get("result") == "tie"
    winner = outcome.get("winner") or (outcome.get("eliminator") if tie else None)
    teams = info["teams"]
    return VenueMatch(
        match_id=match_id,
        played_on=date.fromisoformat(info["dates"][0]),
        season=str(info["season"]),
        venue_name=info["venue"],
        teams=(teams[0], teams[1]),
        innings=tuple(innings),
        winner=winner,
        won_by_runs="runs" in by,
        won_by_wickets="wickets" in by,
        tie=tie,
        method=outcome.get("method"),
        reduced=reduced,
    )


def load_venue_history(directory: Path, names: set[str]) -> tuple[VenueMatch, ...]:
    """Every match in ``directory`` played at a ground called one of ``names``."""
    if not directory.is_dir():
        return ()
    out: list[VenueMatch] = []
    for path in sorted(directory.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or "info" not in data:
            continue
        if data["info"].get("venue") not in names:
            continue
        out.append(parse_venue_match(data, path.stem))
    return tuple(out)


def load_bowling_styles(path: Path) -> dict[str, str]:
    """Player id -> bowling style, from ``backend/data/players/bowling_styles.yaml``."""
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return {
        person_id_for(key): str(entry["bowls"])
        for key, entry in (data.get("bowlers") or {}).items()
        if entry.get("bowls")
    }


def _source(data: dict[str, Any]) -> Source:
    return Source(label=str(data["label"]), url=str(data["url"]), licence=data.get("licence"))


def _pitch_report(data: dict[str, Any]) -> PitchReport:
    reported_at = datetime.fromisoformat(data["reported_at"])
    if reported_at.utcoffset() is None:
        raise ValueError("pitch report timestamp needs a time zone")
    number = None if data.get("number") is None else int(data["number"])
    if number is not None and number < 1:
        raise ValueError("pitch number must be positive")
    return PitchReport(
        number=number,
        soil=data.get("soil"),
        appearance=data.get("appearance"),
        grass_cover=data.get("grass_cover"),
        moisture=data.get("moisture"),
        expected_pace=data.get("expected_pace"),
        expected_spin=data.get("expected_spin"),
        reported_at=reported_at,
        reporters=str(data["reporters"]),
        source=_source(data["source"]),
        quote=str(data["quote"]),
        quote_source=_source(data["quote_source"]),
        batting_first=str(data["batting_first"]),
        chasing=str(data["chasing"]),
    )


def load_venue_info(path: Path) -> VenueInfo | None:
    """The match's venue file (``backend/data/venues/<match>.yaml``); ``None`` if there is none."""
    if not path.exists():
        return None
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    try:
        photo = data.get("photo")
        history = data["history"]
        pitch_report = data.get("pitch_report")
        return VenueInfo(
            name=str(data["name"]),
            city=str(data["city"]),
            country=str(data["country"]),
            latitude=float(data["latitude"]),
            longitude=float(data["longitude"]),
            capacity=None if data.get("capacity") is None else int(data["capacity"]),
            opened=None if data.get("opened") is None else str(data["opened"]),
            ends=tuple(str(e) for e in data.get("ends") or ()),
            surface=data.get("surface"),
            centre_pitches=None
            if data.get("centre_pitches") is None
            else int(data["centre_pitches"]),
            facts_source=_source(data["facts_source"]),
            photo=(
                Photo(
                    path=str(photo["path"]),
                    caption=str(photo["caption"]),
                    credit=str(photo["credit"]),
                    licence=str(photo["licence"]),
                    url=str(photo["url"]),
                )
                if photo
                else None
            ),
            history_folder=str(history["folder"]),
            history_names=tuple(str(n) for n in history["names"]),
            history_source=_source(history["source"]),
            pitch_report=_pitch_report(pitch_report) if pitch_report is not None else None,
        )
    except (KeyError, TypeError, ValueError) as error:
        raise VenueHistoryError(f"{path.name}: {error}") from error
