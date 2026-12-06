"""Shared test setup."""

from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def _no_commentary_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests see the bare Cricsheet match unless they supply a commentary file (ADR 0009)."""
    monkeypatch.setenv("CRICINSIGHTS_COMMENTARY_DIR", str(tmp_path / "no-commentary"))
    monkeypatch.setenv("CRICINSIGHTS_PLAYERS_DIR", str(tmp_path / "no-players"))  # ADR 0010
