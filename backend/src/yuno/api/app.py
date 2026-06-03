"""FastAPI application factory.

Thin HTTP/WebSocket adapter over the application services held in the Container.
The synchronous workflow engine is run in a threadpool so a long agent turn never
blocks the event loop or the live feed.
"""

from __future__ import annotations

import asyncio
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from yuno.api.container import Container, build_container
from yuno.api.routes import agents, channels, monitoring, workflows
from yuno.domain.enums import Channel
from yuno.domain.errors import GuardrailViolation, NotFoundError, ValidationError

# Single source of truth for the API mount point. Everything (incl. the WebSocket
# and the inline health/templates routes) hangs off this, so it can be changed in
# one place without the ALB/Docker health-check paths drifting.
API_PREFIX = "/api"


def create_app(container: Container | None = None) -> FastAPI:
    built = container or build_container()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        built.broadcaster.bind_loop(asyncio.get_running_loop())
        _maybe_start_slack(built)
        yield

    app = FastAPI(title="Yuno", version="0.1.0", lifespan=lifespan)
    app.state.container = built

    # CORS is only needed for the cross-origin dev setup (Vite on :5173 → API on
    # :8000). In the same-origin prod deploy (CloudFront serves SPA + proxies
    # /api) requests are same-origin, so we scope to the configured origins
    # instead of a wildcard rather than leaving the API open to any site.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=built.settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(NotFoundError)
    async def _not_found(_: Request, exc: NotFoundError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(ValidationError)
    async def _invalid(_: Request, exc: ValidationError) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(GuardrailViolation)
    async def _guardrail(_: Request, exc: GuardrailViolation) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    # Health + templates derive their path from API_PREFIX too, so the prefix has
    # exactly one source of truth (the ALB/Docker health checks hit /api/health).
    @app.get(f"{API_PREFIX}/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "runtime": built.settings.runtime}

    @app.get(f"{API_PREFIX}/templates")
    def list_templates() -> list[dict[str, object]]:
        return [t.model_dump() for t in built.templates]

    for router in (agents.router, workflows.router, monitoring.router, channels.router):
        app.include_router(router, prefix=API_PREFIX)
    return app


def _maybe_start_slack(container: Container) -> None:
    """Start the live Slack Socket Mode listener in a daemon thread when tokens
    are configured. No-op (so the demo/tests run keyless) otherwise."""
    settings = container.settings
    if not settings.slack_enabled:
        return

    from yuno.infrastructure.slack.socket_mode import run_socket_mode

    def handle(channel_id: str, user: str, text: str) -> str:
        agent_id = container.agent_for_channel(Channel.SLACK)
        if agent_id is None:
            return ""
        agent = container.agents.get(agent_id)
        reply = container.channel_service.handle_inbound(
            agent, Channel.SLACK, channel_id, text, uuid4().hex
        )
        return reply.text

    thread = threading.Thread(
        target=run_socket_mode,
        args=(settings.slack_app_token, settings.slack_bot_token, handle),
        daemon=True,
    )
    thread.start()
