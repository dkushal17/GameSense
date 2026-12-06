"""Commentary text -> field zone and depth (B7 fallback, PRD §4.6, ADR 0009).

Every placement it returns is ``source = parsed`` and drawn as approximate.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from cricinsights.domain.errors import InvalidConfigError
from cricinsights.domain.fieldview.zones import FieldZones
from cricinsights.domain.models.ball import PlacementDepth

PHRASES_CONFIG_FILE = "commentary_phrases.yaml"


@dataclass(frozen=True, slots=True)
class ZoneHint:
    zone: int
    depth: PlacementDepth


@dataclass(frozen=True, slots=True)
class PhraseMap:
    version: str
    positions: dict[str, ZoneHint]
    fallbacks: dict[str, ZoneHint]
    direction_words: tuple[str, ...]
    weak_direction_words: tuple[str, ...]
    direction_window: int
    outfield_words: frozenset[str]
    inner_words: frozenset[str]
    depth_window: int
    outfield_anywhere: tuple[str, ...]


def normalise(text: str) -> str:
    """Lower case, hyphens and punctuation to spaces, single spaces."""
    text = text.lower().replace("-", " ").replace("\u2019", "'")
    text = re.sub(r"[^a-z0-9' ]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def load_phrase_map(config_dir: Path, zones: FieldZones) -> PhraseMap:
    data = yaml.safe_load((config_dir / PHRASES_CONFIG_FILE).read_text(encoding="utf-8"))
    known = {z.id for z in zones.zones}

    def hints(section: dict[str, Any]) -> dict[str, ZoneHint]:
        out: dict[str, ZoneHint] = {}
        for phrase, hint in section.items():
            if int(hint["zone"]) not in known:
                raise InvalidConfigError(f"commentary phrase {phrase!r}: unknown zone")
            out[normalise(str(phrase))] = ZoneHint(int(hint["zone"]), PlacementDepth(hint["depth"]))
        return out

    return PhraseMap(
        version=str(data["version"]),
        positions=hints(data["positions"]),
        fallbacks=hints(data["fallbacks"]),
        direction_words=tuple(normalise(str(w)) for w in data["direction_words"]),
        weak_direction_words=tuple(normalise(str(w)) for w in data["weak_direction_words"]),
        direction_window=int(data["direction_window"]),
        outfield_words=frozenset(normalise(str(w)) for w in data["outfield_words"]),
        inner_words=frozenset(normalise(str(w)) for w in data["inner_words"]),
        depth_window=int(data["depth_window"]),
        outfield_anywhere=tuple(normalise(str(w)) for w in data["outfield_anywhere"]),
    )


@dataclass(frozen=True, slots=True)
class _Hit:
    start: int  # word index
    hint: ZoneHint


class CommentaryParser:
    def __init__(self, phrases: PhraseMap, zones: FieldZones) -> None:
        self._phrases = phrases
        self._zones = zones
        self._positions = self._pattern(phrases.positions)
        self._fallbacks = self._pattern(phrases.fallbacks)

    @staticmethod
    def _pattern(section: dict[str, ZoneHint]) -> re.Pattern[str]:
        keys = sorted(section, key=len, reverse=True)  # longest phrase wins
        return re.compile(r"\b(" + "|".join(re.escape(k) for k in keys) + r")\b")

    def parse(self, text: str, *, boundary: bool = False) -> ZoneHint | None:
        """Where the ball went, or ``None`` when the text names no position."""
        clean = normalise(text)
        hits = self._hits(clean, self._positions, self._phrases.positions) or self._hits(
            clean, self._fallbacks, self._phrases.fallbacks
        )
        if not hits:
            return None
        words = clean.split(" ")
        chosen = self._between(clean, hits) or self._directed(words, hits)
        if boundary or any(p in clean for p in self._phrases.outfield_anywhere):
            return ZoneHint(chosen.zone, PlacementDepth.OUTER)
        return chosen

    @staticmethod
    def _hits(clean: str, pattern: re.Pattern[str], section: dict[str, ZoneHint]) -> list[_Hit]:
        return [
            _Hit(clean[: m.start()].count(" "), section[m.group(1)])
            for m in pattern.finditer(clean)
        ]

    def _directed(self, words: list[str], hits: list[_Hit]) -> ZoneHint:
        """Where the ball ended up. Positions right after a strong direction word count
        first, and the last of them wins ("past the slip and away to third man"); then
        the first after a weak word ("caught at long-on"); else the first named."""
        p = self._phrases

        def directed(direction_words: tuple[str, ...]) -> list[_Hit]:
            found = []
            for hit in hits:
                before = " ".join(words[max(0, hit.start - p.direction_window) : hit.start])
                if any(re.search(rf"\b{re.escape(w)}\b", before) for w in direction_words):
                    found.append(hit)
            return found

        strong = directed(p.direction_words)
        if strong:
            return self._depth(words, strong[-1])
        weak = directed(p.weak_direction_words)
        return self._depth(words, weak[0] if weak else hits[0])

    def _depth(self, words: list[str], hit: _Hit) -> ZoneHint:
        p = self._phrases
        near = set(words[max(0, hit.start - p.depth_window) : hit.start])
        if near & p.outfield_words:
            return ZoneHint(hit.hint.zone, PlacementDepth.OUTER)
        if near & p.inner_words:
            return ZoneHint(hit.hint.zone, PlacementDepth.INNER)
        return hit.hint

    def _between(self, clean: str, hits: list[_Hit]) -> ZoneHint | None:
        """'between cover and mid-off' -> the zone in the middle of the two."""
        if "between" not in clean.split(" ") or len(hits) < 2:
            return None
        first, second = hits[0].hint, hits[1].hint
        a = self._zones.zone(first.zone).centre
        b = self._zones.zone(second.zone).centre
        gap = (b - a) % 360
        middle = (a + gap / 2) % 360 if gap <= 180 else (b + (360 - gap) / 2) % 360
        depth = (
            PlacementDepth.OUTER
            if PlacementDepth.OUTER in (first.depth, second.depth)
            else first.depth
        )
        return ZoneHint(self._zones.zone_at(middle).id, depth)
