"""Commentary file for the Field View (ADR 0009).

Usage:
  python -m cricinsights.entrypoints.cli.commentary template   # write a file to fill in
  python -m cricinsights.entrypoints.cli.commentary coverage   # how many shots it places
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

from cricinsights.adapters.feeds.replay.commentary_file import delivery_labels, template
from cricinsights.bootstrap import Container, build_container
from cricinsights.config import Settings

MAX_LISTED = 20  # unplaced balls printed by `coverage`


def commentary_path(settings: Settings) -> Path:
    return settings.commentary_dir / f"{settings.match_file.stem}.txt"


def write_template(settings: Settings) -> Path:
    """Write the template next to where the app looks for it; never overwrite."""
    path = commentary_path(settings)
    if path.exists():
        raise FileExistsError(f"{path} already exists")
    c = build_container(settings)
    for event in c.replay_events:
        c.ingest(event)
    feed = c.get_balls(c.record.match.id)
    assert feed is not None
    path.parent.mkdir(parents=True, exist_ok=True)
    text = template(c.record, c.replay_events, [b.text for b in feed.balls])
    path.write_text(text, encoding="utf-8")
    return path


@dataclass(frozen=True)
class Coverage:
    deliveries: int
    with_commentary: int
    scoring_shots: int
    scoring_shots_placed: int
    boundaries: int
    boundaries_placed: int
    unplaced_shots: list[str]  # "innings:label"


def coverage(c: Container) -> Coverage:
    events = c.replay_events
    labels = delivery_labels(events)
    shots = [e for e in events if e.runs_bat > 0]
    boundaries = [e for e in events if e.is_boundary]
    return Coverage(
        deliveries=len(events),
        with_commentary=sum(e.commentary is not None for e in events),
        scoring_shots=len(shots),
        scoring_shots_placed=sum(e.placement is not None for e in shots),
        boundaries=len(boundaries),
        boundaries_placed=sum(e.placement is not None for e in boundaries),
        unplaced_shots=[
            f"{e.innings_no}:{label}"
            for e, label in zip(events, labels, strict=True)
            if e.runs_bat > 0 and e.placement is None
        ],
    )


def _pct(part: int, whole: int) -> str:
    return f"{100 * part / whole:.0f}%" if whole else "-"


def main(argv: list[str]) -> int:
    command = argv[1] if len(argv) > 1 else ""
    settings = Settings()
    if command == "template":
        try:
            print(f"wrote {write_template(settings)}")
        except FileExistsError as exc:
            print(f"{exc}; delete it first to start again")
            return 1
        return 0
    if command == "coverage":
        r = coverage(build_container(settings))
        print(f"file: {commentary_path(settings)}")
        print(f"deliveries with commentary: {r.with_commentary}/{r.deliveries}")
        print(
            f"scoring shots placed: {r.scoring_shots_placed}/{r.scoring_shots}"
            f" ({_pct(r.scoring_shots_placed, r.scoring_shots)})"
        )
        print(
            f"boundaries placed: {r.boundaries_placed}/{r.boundaries}"
            f" ({_pct(r.boundaries_placed, r.boundaries)})"
        )
        if r.unplaced_shots:
            shown = r.unplaced_shots[:MAX_LISTED]
            more = len(r.unplaced_shots) - len(shown)
            print(
                "scoring shots with no position named (innings:ball): "
                + ", ".join(shown)
                + (f" ... and {more} more" if more else "")
            )
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main(sys.argv))
