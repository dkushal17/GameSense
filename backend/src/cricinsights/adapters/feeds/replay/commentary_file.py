"""Match commentary file -> commentary text, parsed placement and batting hands (ADR 0009).

Format (UTF-8 text, one delivery per line; ``#`` starts a comment)::

    left_handed: B Sai Sudharsan, Washington Sundar
    [innings 1]
    0.1 | B Kumar to Shubman Gill, no run | defended back to the bowler
    0.2 | B Kumar to Shubman Gill, FOUR | driven through extra cover

The middle column is written by the template and only helps you find the ball; the last
column is the commentary. ``0.1 driven through cover`` (no columns) also works. A wide and
the ball bowled again share a label and are matched in order, as in the feed.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from cricinsights.adapters.parsing.commentary_parser import CommentaryParser
from cricinsights.application.dto.ball_event import BallEvent, PlacementDTO
from cricinsights.application.dto.match_record import MatchRecord
from cricinsights.domain.models.match import TeamSheet
from cricinsights.domain.models.player import BattingHand
from cricinsights.domain.values.overs import BALLS_PER_OVER

COLUMN = " | "
PLACEMENT_SOURCE = "commentary"
_INNINGS = re.compile(r"^\[innings (\d+)\]$", re.IGNORECASE)
_LINE = re.compile(r"^(\d+)\.(\d+)(?:\s+(.*))?$")
_LEFT = "left_handed:"
_NO_SHOT = {"wide", "bye", "legbye", "penalty"}  # the batter did not hit these


class CommentaryFormatError(ValueError):
    """The commentary file cannot be read or does not fit the match."""


@dataclass(frozen=True, slots=True)
class CommentaryFile:
    left_handed: tuple[str, ...]
    entries: Mapping[tuple[int, str], tuple[str, ...]]  # (innings, label) -> texts in order


def delivery_labels(events: Iterable[BallEvent]) -> list[str]:
    """The feed's over label for each event (``0.3``; extras repeat the next ball's label)."""
    labels: list[str] = []
    legal_in_over: dict[tuple[int, int], int] = defaultdict(int)
    for e in events:
        key = (e.innings_no, e.over_no)
        labels.append(f"{e.over_no}.{min(legal_in_over[key] + 1, BALLS_PER_OVER)}")
        legal_in_over[key] += int(e.legal_ball)
    return labels


def read_commentary(text: str) -> CommentaryFile:
    left: list[str] = []
    entries: dict[tuple[int, str], list[str]] = defaultdict(list)
    innings: int | None = None
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.lower().startswith(_LEFT):
            left += [n.strip() for n in line[len(_LEFT) :].split(",") if n.strip()]
            continue
        if header := _INNINGS.match(line):
            innings = int(header.group(1))
            continue
        ball = _LINE.match(line)
        if ball is None:
            raise CommentaryFormatError(f"line {number}: expected '<over>.<ball> <text>'")
        if innings is None:
            raise CommentaryFormatError(f"line {number}: put '[innings 1]' before the balls")
        rest = ball.group(3) or ""
        if rest.startswith("|"):  # "| outcome | commentary" or "| commentary"
            parts = rest.split("|", 2)
            rest = parts[2] if len(parts) == 3 else parts[1]
        commentary = rest.strip()
        entries[(innings, f"{ball.group(1)}.{ball.group(2)}")].append(commentary)
    return CommentaryFile(tuple(left), {k: tuple(v) for k, v in entries.items()})


def apply_commentary(
    record: MatchRecord,
    events: Sequence[BallEvent],
    commentary: CommentaryFile,
    parser: CommentaryParser,
) -> tuple[MatchRecord, tuple[BallEvent, ...]]:
    """Events with commentary and parsed placement; players with their batting hand."""
    labels = delivery_labels(events)
    wanted: dict[tuple[int, str], int] = defaultdict(int)
    for innings_no, label in ((e.innings_no, lab) for e, lab in zip(events, labels, strict=True)):
        wanted[(innings_no, label)] += 1
    for key, texts in commentary.entries.items():
        if key not in wanted:
            raise CommentaryFormatError(f"innings {key[0]} has no ball {key[1]}")
        if len(texts) > wanted[key]:
            raise CommentaryFormatError(
                f"innings {key[0]} ball {key[1]}: {len(texts)} lines for {wanted[key]} deliveries"
            )

    seen: dict[tuple[int, str], int] = defaultdict(int)
    enriched: list[BallEvent] = []
    for event, label in zip(events, labels, strict=True):
        key = (event.innings_no, label)
        texts = commentary.entries.get(key, ())
        text = texts[seen[key]] if seen[key] < len(texts) else ""
        seen[key] += 1
        if not text:
            enriched.append(event)
            continue
        update: dict[str, object] = {"commentary": text}
        if event.extras_type not in _NO_SHOT:
            hint = parser.parse(text, boundary=event.is_boundary)
            if hint is not None:
                update["placement"] = PlacementDTO(
                    zone=hint.zone, depth=hint.depth.value, source="parsed"
                )
        enriched.append(event.model_copy(update=update))
    record = _with_hands(record, commentary.left_handed)
    if any(e.placement is not None for e in enriched):
        record = replace(record, placement_source=PLACEMENT_SOURCE)
    return record, tuple(enriched)


def _with_hands(record: MatchRecord, left_handed: Sequence[str]) -> MatchRecord:
    known = {
        e.player.name.casefold() for s in (record.match.home, record.match.away) for e in s.players
    }
    unknown = [n for n in left_handed if n.casefold() not in known]
    if unknown:
        raise CommentaryFormatError(f"left_handed: no player named {', '.join(unknown)}")
    lefts = {n.casefold() for n in left_handed}

    def sheet(s: TeamSheet) -> TeamSheet:
        players = tuple(
            replace(
                e,
                player=replace(
                    e.player,
                    batting_hand=BattingHand.LEFT
                    if e.player.name.casefold() in lefts
                    else BattingHand.RIGHT,
                ),
            )
            for e in s.players
        )
        return replace(s, players=players)

    match = replace(record.match, home=sheet(record.match.home), away=sheet(record.match.away))
    return replace(record, match=match)


def load_commentary(
    path: Path,
    record: MatchRecord,
    events: Sequence[BallEvent],
    parser: CommentaryParser,
) -> tuple[MatchRecord, tuple[BallEvent, ...]]:
    """Apply ``path`` if it exists; otherwise return the match unchanged."""
    if not path.exists():
        return record, tuple(events)
    try:
        commentary = read_commentary(path.read_text(encoding="utf-8"))
        return apply_commentary(record, events, commentary, parser)
    except CommentaryFormatError as exc:
        raise CommentaryFormatError(f"{path.name}: {exc}") from exc


def template(record: MatchRecord, events: Sequence[BallEvent], outcomes: Sequence[str]) -> str:
    """A file to fill in: one line per delivery with its label and outcome."""
    names = [e.player.name for s in (record.match.home, record.match.away) for e in s.players]
    lines = [
        f"# Commentary for {record.match.home.team.name} v {record.match.away.team.name}",
        "# Paste each ball's commentary after the last ' | '. Lines left empty are skipped.",
        "# Players: " + ", ".join(names),
        _LEFT + " ",
    ]
    innings = None
    for event, label, outcome in zip(events, delivery_labels(events), outcomes, strict=True):
        if event.innings_no != innings:
            innings = event.innings_no
            lines += ["", f"[innings {innings}]"]
        lines.append(f"{label}{COLUMN}{outcome}{COLUMN}")
    return "\n".join(lines) + "\n"
