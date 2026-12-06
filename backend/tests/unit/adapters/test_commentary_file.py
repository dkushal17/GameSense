"""PT.32: commentary file -> commentary, parsed placement and batting hands."""

from __future__ import annotations

from pathlib import Path

import pytest

from cricinsights.adapters.feeds.replay.commentary_file import (
    CommentaryFormatError,
    apply_commentary,
    delivery_labels,
    load_commentary,
    read_commentary,
)
from cricinsights.adapters.feeds.replay.cricsheet_loader import load_match_file
from cricinsights.adapters.parsing.commentary_parser import CommentaryParser, load_phrase_map
from cricinsights.application.dto.ball_event import BallEvent
from cricinsights.application.dto.match_record import MatchRecord
from cricinsights.config import REPO_ROOT, Settings, load_field_zones
from cricinsights.domain.models.player import BattingHand
from cricinsights.entrypoints.cli import commentary as cli

MATCH = load_match_file(Settings().match_file)
ZONES = load_field_zones(REPO_ROOT / "config")
PARSER = CommentaryParser(load_phrase_map(REPO_ROOT / "config", ZONES), ZONES)
INN1 = [e for e in MATCH.events if e.innings_no == 1]


def test_labels_match_the_feed_and_extras_share_the_next_label() -> None:
    labels = delivery_labels(MATCH.events)
    assert labels[:7] == ["0.1", "0.2", "0.3", "0.4", "0.5", "0.5", "0.5"]
    assert [e.extras_type for e in INN1[4:7]] == ["wide", "wide", "none"]


def test_read_both_line_styles() -> None:
    parsed = read_commentary(
        "# comment\nleft_handed: A, B\n[innings 1]\n0.1 | X to Y, no run | defended\n"
        "0.2 driven through cover\n0.3 | X to Y, 1 run | \n[Innings 2]\n0.1 | pushed to mid-on\n"
    )
    assert parsed.left_handed == ("A", "B")
    assert parsed.entries == {
        (1, "0.1"): ("defended",),
        (1, "0.2"): ("driven through cover",),
        (1, "0.3"): ("",),
        (2, "0.1"): ("pushed to mid-on",),
    }


@pytest.mark.parametrize(
    ("text", "error"),
    [
        ("[innings 1]\nhello\n", "line 2"),
        ("0.1 | defended\n", "innings 1"),
    ],
)
def test_bad_lines_are_reported(text: str, error: str) -> None:
    with pytest.raises(CommentaryFormatError, match=error):
        read_commentary(text)


def apply(text: str) -> tuple[MatchRecord, list[BallEvent]]:
    record, events = apply_commentary(MATCH.record, MATCH.events, read_commentary(text), PARSER)
    return record, list(events)


def test_commentary_and_placement_are_added_to_the_right_balls() -> None:
    text = (
        "left_handed: B Sai Sudharsan\n[innings 1]\n"
        "0.3 | ... | FOUR, driven through extra cover\n"
        "0.5 | wide | wide, down the leg side past fine leg\n"
        "0.5 | wide | \n"
        "0.5 | ... | defended to mid-off\n"
    )
    _, events = apply(text)
    by_seq = {e.seq: e for e in events}
    third, first_wide, second_wide, legal = (by_seq[n] for n in (3, 5, 6, 7))
    assert third.placement is not None and legal.placement is not None
    assert third.commentary == "FOUR, driven through extra cover"
    assert (third.placement.zone, third.placement.depth, third.placement.source) == (
        3,
        "outer",
        "parsed",
    )
    assert first_wide.commentary is not None and first_wide.placement is None  # not a shot
    assert second_wide.commentary is None  # empty line: nothing added
    assert (legal.placement.zone, legal.placement.depth) == (2, "inner")
    untouched = [e for e in events if e.seq not in (3, 5, 7)]
    assert all(e.commentary is None and e.placement is None for e in untouched)


def test_left_handers_are_marked_and_everyone_else_is_right_handed() -> None:
    record, _ = apply("left_handed: b sai sudharsan, V Kohli\n")
    hands = {
        e.player.name: e.player.batting_hand
        for s in (record.match.home, record.match.away)
        for e in s.players
    }
    assert hands["B Sai Sudharsan"] is BattingHand.LEFT
    assert hands["V Kohli"] is BattingHand.LEFT
    assert hands["Shubman Gill"] is BattingHand.RIGHT
    assert record.placement_source is None  # hands only: nothing placed


def test_a_placed_ball_marks_the_match_source() -> None:
    record, _ = apply("[innings 1]\n0.3 | x | FOUR, through cover\n")
    assert record.placement_source == "commentary"


@pytest.mark.parametrize(
    ("text", "error"),
    [
        ("left_handed: Nobody Here\n", "no player named Nobody Here"),
        ("[innings 1]\n0.7 | x\n", "innings 1 has no ball 0.7"),
        ("[innings 3]\n0.1 | x\n", "innings 3 has no ball 0.1"),
        ("[innings 1]\n0.1 | a\n0.1 | b\n", "2 lines for 1 deliveries"),
    ],
)
def test_lines_that_do_not_fit_the_match_fail_fast(text: str, error: str) -> None:
    with pytest.raises(CommentaryFormatError, match=error):
        apply(text)


def test_missing_file_changes_nothing(tmp_path: Path) -> None:
    record, events = load_commentary(tmp_path / "none.txt", MATCH.record, MATCH.events, PARSER)
    assert record is MATCH.record and events == MATCH.events


def test_load_names_the_file_in_errors(tmp_path: Path) -> None:
    path = tmp_path / "m.txt"
    path.write_text("[innings 1]\n9.9 | x\n", encoding="utf-8")
    with pytest.raises(CommentaryFormatError, match=r"m\.txt: innings 1 has no ball 9\.9"):
        load_commentary(path, MATCH.record, MATCH.events, PARSER)


def test_template_round_trip_and_coverage(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    settings = Settings(commentary_dir=tmp_path)
    path = cli.write_template(settings)
    text = path.read_text(encoding="utf-8")
    assert text.count("\n0.1 | ") == 2
    assert "0.3 | JA Duffy to B Sai Sudharsan, FOUR | \n" in text
    with pytest.raises(FileExistsError):
        cli.write_template(settings)

    # An untouched template adds nothing.
    from cricinsights.bootstrap import build_container

    report = cli.coverage(build_container(settings))
    assert report.with_commentary == 0 and report.boundaries == 43

    # Fill in the first four and check the report.
    path.write_text(
        text.replace(
            "0.3 | JA Duffy to B Sai Sudharsan, FOUR | \n",
            "0.3 | JA Duffy to B Sai Sudharsan, FOUR | FOUR, flicked to fine leg\n",
        ),
        encoding="utf-8",
    )
    report = cli.coverage(build_container(settings))
    assert (report.with_commentary, report.boundaries_placed) == (1, 1)
    assert "1:0.4" in report.unplaced_shots


def test_cli_main(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("CRICINSIGHTS_COMMENTARY_DIR", str(tmp_path))
    assert cli.main(["x", "template"]) == 0
    assert cli.main(["x", "template"]) == 1
    assert cli.main(["x", "coverage"]) == 0
    out = capsys.readouterr().out
    assert "boundaries placed: 0/43" in out
    assert "... and 126 more" in out
    assert cli.main(["x"]) == 2


def test_the_shipped_commentary_file_fits_the_match() -> None:
    """backend/data/commentary/<match>.txt must always load (it is what the app reads)."""
    path = REPO_ROOT / "backend" / "data" / "commentary" / f"{Settings().match_file.stem}.txt"
    if path.exists():
        load_commentary(path, MATCH.record, MATCH.events, PARSER)
