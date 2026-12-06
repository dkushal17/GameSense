"""Venues."""

from __future__ import annotations

from dataclasses import dataclass

from cricinsights.domain.errors import InvalidModelError


@dataclass(frozen=True, slots=True)
class Venue:
    id: str
    name: str
    city: str | None = None

    def __post_init__(self) -> None:
        if not self.id or not self.name.strip():
            raise InvalidModelError("venue needs an id and a name")
