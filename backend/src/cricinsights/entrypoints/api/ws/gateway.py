"""WebSocket gateway: snapshot on connect, then ordered ball + pressure updates and heartbeats.

Forwards updates only; all cricket logic lives in the use cases it calls.
"""

from __future__ import annotations

import asyncio
from uuid import UUID

from fastapi import WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from cricinsights.adapters.messaging.memory_broadcaster import ControlSignal, Notice
from cricinsights.application.dto.ball_event import BallEvent
from cricinsights.bootstrap import Container
from cricinsights.entrypoints.api.replay import ReplayController
from cricinsights.entrypoints.api.ws.messages import (
    BallMessage,
    CorrectionMessage,
    HeartbeatMessage,
    PressureMessage,
    ReplayMessage,
    SnapshotMessage,
)

UNKNOWN_MATCH_CLOSE_CODE = 4404


async def serve_match_socket(
    ws: WebSocket, match_id: str, container: Container, replay: ReplayController
) -> None:
    if container.catalog.get(match_id) is None:
        await ws.close(code=UNKNOWN_MATCH_CLOSE_CODE)
        return
    await ws.accept()
    key = UUID(match_id)
    queue = container.broadcaster.subscribe(key)  # subscribe first: no gap before snapshot
    try:
        last_seq = await _send_snapshot(ws, match_id, container, replay)
        while True:
            try:
                notice = await asyncio.wait_for(
                    queue.get(), timeout=container.settings.heartbeat_seconds
                )
            except TimeoutError:
                await _send(ws, HeartbeatMessage(last_seq=last_seq))
                continue
            pending = [notice, *_drain(queue)]
            new_balls = sorted(
                n.seq for n in pending if not isinstance(n, ControlSignal) and n.seq > last_seq
            )
            reset = any(isinstance(n, ControlSignal) and n.kind == "reset" for n in pending)
            correction = any(isinstance(n, BallEvent) and n.version > 1 for n in pending)
            if reset:
                last_seq = await _send_snapshot(ws, match_id, container, replay)
                continue
            if correction:
                last_seq = await _send_correction(ws, match_id, container, replay)
                continue
            if len(new_balls) > 1:
                # Backlog such as "jump to end": one authoritative snapshot
                # (it carries the replay status) instead of N rebuilt ball messages.
                last_seq = await _send_snapshot(ws, match_id, container, replay)
                continue
            for seq in new_balls:
                last_seq = await _send_ball(ws, match_id, seq, container, replay)
            if any(isinstance(n, ControlSignal) for n in pending):
                await _send(ws, ReplayMessage(replay=replay.status()))
    except WebSocketDisconnect:
        pass
    finally:
        container.broadcaster.unsubscribe(key, queue)


def _drain(queue: asyncio.Queue[Notice]) -> list[Notice]:
    drained: list[Notice] = []
    while not queue.empty():
        drained.append(queue.get_nowait())
    return drained


async def _send_authoritative(
    ws: WebSocket,
    match_id: str,
    container: Container,
    replay: ReplayController,
    kind: type[SnapshotMessage] | type[CorrectionMessage],
) -> int:
    detail = container.get_match(match_id)
    balls = container.get_balls(match_id)
    assert detail is not None and balls is not None
    await _send(
        ws,
        kind(last_seq=balls.last_seq, match=detail, balls=balls.balls, replay=replay.status()),
    )
    return balls.last_seq


async def _send_snapshot(
    ws: WebSocket, match_id: str, container: Container, replay: ReplayController
) -> int:
    return await _send_authoritative(ws, match_id, container, replay, SnapshotMessage)


async def _send_correction(
    ws: WebSocket, match_id: str, container: Container, replay: ReplayController
) -> int:
    return await _send_authoritative(ws, match_id, container, replay, CorrectionMessage)


async def _send_ball(
    ws: WebSocket, match_id: str, seq: int, container: Container, replay: ReplayController
) -> int:
    feed = container.get_balls(match_id, since_seq=seq - 1)
    detail = container.get_match(match_id)
    assert feed is not None and detail is not None
    ball = next((b for b in feed.balls if b.seq == seq), None)
    if ball is None:
        # A correction re-numbers into an earlier delivery: resend authoritative state.
        return await _send_correction(ws, match_id, container, replay)
    await _send(ws, BallMessage(seq=seq, ball=ball, match=detail, replay=replay.status()))
    pressure = container.get_pressure(match_id, innings_no=ball.innings_no)
    points = pressure.innings[0].points if pressure and pressure.innings else []
    point = next((p for p in reversed(points) if p.seq == seq), None)
    if point is not None:  # legal deliveries only
        await _send(ws, PressureMessage(seq=seq, point=point))
    return seq


async def _send(ws: WebSocket, message: BaseModel) -> None:
    await ws.send_text(message.model_dump_json())
