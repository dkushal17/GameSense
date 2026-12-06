"""Load match timeline milestones and verified dew observations (PA.11)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import yaml

from cricinsights.application.dto.conditions import (
    BallClockEntry,
    CheckedSource,
    DewObservation,
    InningsBreak,
    InningsMilestone,
    MatchTimeline,
)

DEFAULT_UNCONFIRMED_STATUS = "On-field dew not confirmed."


class ConditionsFormatError(ValueError):
    """The match conditions/timeline file is malformed."""


def _parse_dt(raw: Any, *, field_name: str) -> datetime:
    try:
        dt = datetime.fromisoformat(str(raw))
    except ValueError as error:
        raise ConditionsFormatError(f"{field_name}: invalid timestamp {raw!r}") from error
    if dt.tzinfo is None:
        raise ConditionsFormatError(f"{field_name}: timestamp must include timezone offset")
    return dt


def build_estimated_ball_clock(innings: Sequence[InningsMilestone]) -> dict[int, BallClockEntry]:
    """Build per-delivery estimated timestamps by linear interpolation across each innings."""
    clock: dict[int, BallClockEntry] = {}
    for inn in innings:
        count = inn.seq_end - inn.seq_start + 1
        span_seconds = (inn.end - inn.start).total_seconds()
        step_seconds = span_seconds / (count - 1) if count > 1 else 0.0
        for offset, seq in enumerate(range(inn.seq_start, inn.seq_end + 1)):
            ts = inn.start + timedelta(seconds=round(offset * step_seconds))
            clock[seq] = BallClockEntry(
                seq=seq,
                innings_no=inn.innings_no,
                timestamp=ts,
                is_estimated=True,
                source=f"Estimated from verified {inn.source}",
            )
    return clock


def parse_match_timeline(raw: dict[str, Any]) -> MatchTimeline:
    """Parse and validate match timing milestones and verified dew observations."""
    try:
        scheduled_start = _parse_dt(raw["scheduled_start"], field_name="scheduled_start")
        innings_raw = raw["innings"]
        if not isinstance(innings_raw, list) or not innings_raw:
            raise ConditionsFormatError("innings: must be a non-empty list")

        milestones: list[InningsMilestone] = []
        seen_innings: set[int] = set()
        for idx, item in enumerate(innings_raw):
            innings_no = int(item["innings_no"])
            if innings_no in seen_innings:
                raise ConditionsFormatError(f"innings[{idx}]: duplicate innings_no {innings_no}")
            seen_innings.add(innings_no)
            seq_start = int(item["seq_start"])
            seq_end = int(item["seq_end"])
            if seq_start < 1 or seq_end < seq_start:
                raise ConditionsFormatError(
                    f"innings[{idx}]: invalid seq range {seq_start}..{seq_end}"
                )
            start = _parse_dt(item["start"], field_name=f"innings[{idx}].start")
            end = _parse_dt(item["end"], field_name=f"innings[{idx}].end")
            if end < start:
                raise ConditionsFormatError(f"innings[{idx}]: end before start")
            if milestones and start < milestones[-1].end:
                raise ConditionsFormatError(f"innings[{idx}]: overlaps previous innings")
            if milestones and seq_start <= milestones[-1].seq_end:
                raise ConditionsFormatError(f"innings[{idx}]: seq overlaps previous innings")
            milestones.append(
                InningsMilestone(
                    innings_no=innings_no,
                    seq_start=seq_start,
                    seq_end=seq_end,
                    start=start,
                    end=end,
                    source=str(item["source"]),
                )
            )

        break_raw = raw.get("innings_break")
        innings_break: InningsBreak | None = None
        if break_raw is not None:
            b_start = _parse_dt(break_raw["start"], field_name="innings_break.start")
            b_end = _parse_dt(break_raw["end"], field_name="innings_break.end")
            if b_end < b_start:
                raise ConditionsFormatError("innings_break: end before start")
            innings_break = InningsBreak(start=b_start, end=b_end)

        checked = tuple(
            CheckedSource(
                label=str(c["label"]),
                url=str(c.get("url") or ""),
                note=str(c["note"]),
            )
            for c in raw.get("checked_sources", [])
        )

        observations: list[DewObservation] = []
        for idx, obs in enumerate(raw.get("dew_observations", [])):
            url = str(obs.get("source_url") or "").strip()
            summary = str(obs.get("summary") or "").strip()
            if not url or not summary:
                raise ConditionsFormatError(
                    f"dew_observations[{idx}]: verified observation requires source_url and summary"
                )
            inn_val = obs.get("innings_no")
            over_val = obs.get("over_ref")
            observations.append(
                DewObservation(
                    timestamp=_parse_dt(obs["timestamp"], field_name=f"dew_observations[{idx}]"),
                    source_label=str(obs["source_label"]),
                    source_url=url,
                    innings_no=int(inn_val) if inn_val is not None else None,
                    over_ref=str(over_val) if over_val is not None else None,
                    summary=summary,
                )
            )

        status = str(raw.get("dew_observations_status") or DEFAULT_UNCONFIRMED_STATUS)
        if not observations and not status.strip():
            status = DEFAULT_UNCONFIRMED_STATUS

        milestones_tuple = tuple(milestones)
        return MatchTimeline(
            match_id_key=str(raw["match_id_key"]),
            timezone=str(raw["timezone"]),
            scheduled_start=scheduled_start,
            delivery_timestamps_available=bool(raw["delivery_timestamps_available"]),
            timeline_note=str(raw["timeline_note"]),
            innings=milestones_tuple,
            innings_break=innings_break,
            dew_observations_status=status,
            checked_sources=checked,
            dew_observations=tuple(observations),
            ball_clock=build_estimated_ball_clock(milestones_tuple),
        )
    except KeyError as error:
        raise ConditionsFormatError(f"missing conditions field {error.args[0]!r}") from error
    except (TypeError, ValueError) as error:
        if isinstance(error, ConditionsFormatError):
            raise
        raise ConditionsFormatError(str(error)) from error


def load_match_timeline(path: Path) -> MatchTimeline | None:
    """Read ``<conditions_dir>/<match>.yaml`` if present, else return ``None``."""
    if not path.is_file():
        return None
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ConditionsFormatError(f"{path.name}: top-level YAML value must be a mapping")
    return parse_match_timeline(raw)
