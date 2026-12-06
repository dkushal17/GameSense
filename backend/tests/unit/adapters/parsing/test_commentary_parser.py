"""PT.31: commentary text -> zone and depth (config/commentary_phrases.yaml).

The labelled lines below are written in the usual ball-by-ball commentary style; each is
labelled with the zone a scorer would mark (config/zones.yaml) and the depth.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from cricinsights.adapters.parsing.commentary_parser import (
    CommentaryParser,
    ZoneHint,
    load_phrase_map,
    normalise,
)
from cricinsights.config import REPO_ROOT, load_field_zones
from cricinsights.domain.errors import InvalidConfigError
from cricinsights.domain.models.ball import PlacementDepth

ZONES = load_field_zones(REPO_ROOT / "config")
PARSER = CommentaryParser(load_phrase_map(REPO_ROOT / "config", ZONES), ZONES)
IN, OUT = PlacementDepth.INNER, PlacementDepth.OUTER

# (text, zone, depth) for boundaries: the Done Gate needs >= 85% exact zone.
BOUNDARIES = [
    ("Kumar to Gill, FOUR, full and wide, driven gloriously through extra cover", 3, OUT),
    ("Hazlewood to Buttler, FOUR, short and wide, slapped over point", 5, OUT),
    ("FOUR, pulled away in front of square, races to the square leg boundary", 13, OUT),
    ("SIX, that's huge! Down the track and launched over long-on", 16, OUT),
    ("FOUR, a thick edge flies past the diving slip and runs away to third man", 7, OUT),
    ("FOUR, flicked off the pads, fine leg had no chance", 10, OUT),
    ("SIX, slog swept into the stands at cow corner", 15, OUT),
    ("FOUR, punched off the back foot past mid-off", 2, OUT),
    ("SIX, clears the ropes over long-off with ease", 2, OUT),
    ("FOUR, cut hard, beats backward point", 6, OUT),
    ("FOUR, drilled straight down the ground, the bowler ducks", 1, OUT),
    ("SIX, scooped over the keeper's head, fine and long", 9, OUT),
    ("FOUR, leans into the drive, threads the gap between cover and mid-off", 3, OUT),
    ("FOUR, swept fine, beats short fine leg", 10, OUT),
    ("SIX, pulled over deep mid-wicket", 14, OUT),
    ("FOUR, guided late to third man", 7, OUT),
    ("FOUR, lofted over mid-on, one bounce over the rope", 16, OUT),
    ("SIX, hits it flat over the bowler's head into the sightscreen", 1, OUT),
    ("FOUR, top edge sails over the keeper", 9, OUT),
    ("FOUR, worked through mid-wicket, beats the man in the deep", 14, OUT),
    ("FOUR, driven through the covers, no stopping that", 4, OUT),
    ("SIX, gets under it and dumps it over long leg", 11, OUT),
    ("FOUR, short and wide, cut to the sweeper cover boundary and it beats him", 4, OUT),
    ("FOUR, uppercut over the slips and away to fine third man", 8, OUT),
    ("FOUR, nudged behind square on the leg side, beats backward square", 12, OUT),
    ("SIX, heaved over wide long-on", 15, OUT),
    ("FOUR, the man at mid-off had no chance as it raced through cover", 4, OUT),
    ("FOUR, edged, and it flies wide of the keeper, fine leg can only watch", 9, OUT),
]

# (text, zone, depth or None for "no position named")
OTHERS = [
    ("1 run, pushed to mid-off for a quick single", 2, IN),
    ("no run, defended back to the bowler", 1, IN),
    ("1 run, dropped to the leg side and they scamper through", 13, IN),
    ("2 runs, driven to deep cover, they come back for the second", 4, OUT),
    ("1 run, worked to deep square leg", 13, OUT),
    ("OUT! Caught at long-on, holed out", 16, OUT),
    ("1 run, tapped to short third man", 7, IN),
    ("no run, beaten outside off, through to the keeper", 9, IN),
    ("no run, defended", None, None),
    ("2 runs, pulled, fielded in the deep", None, None),
]


def zone_accuracy(cases: list[tuple[str, int, PlacementDepth]]) -> float:
    hits = 0
    for text, zone, _ in cases:
        got = PARSER.parse(text, boundary=True)
        hits += got is not None and got.zone == zone
    return hits / len(cases)


def test_boundary_zone_accuracy_meets_the_gate() -> None:
    assert zone_accuracy(BOUNDARIES) >= 0.85


@pytest.mark.parametrize(("text", "zone", "depth"), BOUNDARIES)
def test_boundaries_always_reach_the_outfield(text: str, zone: int, depth: PlacementDepth) -> None:
    got = PARSER.parse(text, boundary=True)
    assert got is not None and got.depth is OUT


@pytest.mark.parametrize(("text", "zone", "depth"), OTHERS)
def test_other_balls(text: str, zone: int | None, depth: PlacementDepth | None) -> None:
    got = PARSER.parse(text)
    assert got == (None if zone is None else ZoneHint(zone, depth))  # type: ignore[arg-type]


def test_normalise() -> None:
    assert normalise("Mid-Wicket!  over   LONG-ON\u2019s head") == "mid wicket over long on's head"


def test_reported_accuracy() -> None:
    print(f"boundary zone accuracy: {zone_accuracy(BOUNDARIES):.0%} of {len(BOUNDARIES)}")


def test_longest_phrase_wins() -> None:
    assert PARSER.parse("flicked to backward square leg") == ZoneHint(12, IN)
    assert PARSER.parse("dabbed to square leg") == ZoneHint(13, IN)


def test_unknown_zone_in_phrase_config_fails(tmp_path: Path) -> None:
    text = (REPO_ROOT / "config" / "commentary_phrases.yaml").read_text(encoding="utf-8")
    (tmp_path / "commentary_phrases.yaml").write_text(
        text.replace('"gully":                    { zone: 7,', '"gully": { zone: 99,'),
        encoding="utf-8",
    )
    with pytest.raises(InvalidConfigError, match="gully"):
        load_phrase_map(tmp_path, ZONES)
