"""Replays the loaded match ball by ball into ``IngestBallEvent`` (prototype, ADR 0004).

Runs inside the API's asyncio loop. All methods must be called from that loop.
"""

from __future__ import annotations

import asyncio
import contextlib
from uuid import UUID

from cricinsights.adapters.messaging.memory_broadcaster import ControlSignal
from cricinsights.bootstrap import Container
from cricinsights.entrypoints.api.schemas.replay import ReplayStateName, ReplayStatusOut


class ReplayError(ValueError):
    """A replay command that cannot be applied (e.g. speed out of range)."""


class ReplayController:
    def __init__(self, container: Container) -> None:
        self._c = container
        self._events = container.replay_events
        self._match_id = UUID(container.record.match.id)
        self._position = 0
        self._speed = container.settings.default_replay_speed
        self._task: asyncio.Task[None] | None = None
        self._paused = False

    # --- queries ---------------------------------------------------------------------

    @property
    def state(self) -> ReplayStateName:
        if self._position >= len(self._events):
            return "finished"
        if self._task is not None and not self._task.done():
            return "playing"
        return "paused" if self._paused else "idle"

    def status(self) -> ReplayStatusOut:
        return ReplayStatusOut(
            state=self.state,
            speed=self._speed,
            position=self._position,
            total=len(self._events),
            seconds_per_ball=self._interval(),
        )

    # --- commands --------------------------------------------------------------------

    def play(self) -> None:
        if self.state in ("playing", "finished"):
            return
        self._paused = False
        self._task = asyncio.get_running_loop().create_task(self._run())
        self._announce()

    async def pause(self) -> None:
        if self.state != "playing":
            return
        await self._stop_task()
        self._paused = True
        self._announce()

    def step(self) -> None:
        if self.state == "playing":
            return
        if self._ingest_next():
            self._paused = True
            self._announce()

    async def finish(self) -> None:
        await self._stop_task()
        while self._ingest_next():
            pass
        self._announce()

    async def reset(self) -> None:
        await self._stop_task()
        self._c.store.reset(self._match_id)
        self._position = 0
        self._paused = False
        self._c.broadcaster.signal(self._match_id, ControlSignal("reset"))

    def set_speed(self, speed: float) -> None:
        s = self._c.settings
        if not s.min_replay_speed <= speed <= s.max_replay_speed:
            raise ReplayError(
                f"speed must be between {s.min_replay_speed} and {s.max_replay_speed}"
            )
        self._speed = speed
        self._announce()

    async def shutdown(self) -> None:
        await self._stop_task()

    # --- internals -------------------------------------------------------------------

    def _interval(self) -> float:
        return self._c.settings.replay_seconds_per_ball / self._speed

    def _ingest_next(self) -> bool:
        if self._position >= len(self._events):
            return False
        self._c.ingest(self._events[self._position])
        self._position += 1
        return True

    async def _run(self) -> None:
        while self._position < len(self._events):
            await asyncio.sleep(self._interval())
            self._ingest_next()
        self._announce()

    async def _stop_task(self) -> None:
        task, self._task = self._task, None
        if task is not None and not task.done():
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

    def _announce(self) -> None:
        self._c.broadcaster.signal(self._match_id, ControlSignal("replay"))
