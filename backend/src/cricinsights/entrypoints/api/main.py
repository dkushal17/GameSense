"""FastAPI app factory.

Run:  uvicorn --factory cricinsights.entrypoints.api.main:create_app --port 8000
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware

from cricinsights.bootstrap import Container, build_container
from cricinsights.entrypoints.api.replay import ReplayController
from cricinsights.entrypoints.api.routers import matches
from cricinsights.entrypoints.api.ws.gateway import serve_match_socket


def create_app(container: Container | None = None) -> FastAPI:
    c = container or build_container()
    replay = ReplayController(c)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        await replay.shutdown()

    app = FastAPI(title="Cricket Live Insights", version="0.1.0", lifespan=lifespan)
    app.state.container = c
    app.state.replay = replay
    app.add_middleware(
        CORSMiddleware,
        allow_origins=c.settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(matches.router)

    @app.get("/health", tags=["health"])
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.websocket("/ws/matches/{match_id}")
    async def match_socket(ws: WebSocket, match_id: str) -> None:
        await serve_match_socket(ws, match_id, c, replay)

    return app
