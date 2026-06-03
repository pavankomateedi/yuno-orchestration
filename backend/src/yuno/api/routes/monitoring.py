"""Live monitoring: run history, a run's persisted message trail, and the
real-time feed over WebSocket."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from yuno.api.container import Container
from yuno.api.deps import get_container
from yuno.application.runs import RunSummary
from yuno.domain.messaging import Message

router = APIRouter(tags=["monitoring"])


@router.get("/runs")
def list_runs(container: Container = Depends(get_container)) -> list[RunSummary]:
    return container.runs.list()


@router.get("/runs/{run_id}")
def get_run(run_id: str, container: Container = Depends(get_container)) -> RunSummary | None:
    return container.runs.get(run_id)


@router.get("/runs/{run_id}/messages")
def run_messages(run_id: str, container: Container = Depends(get_container)) -> list[Message]:
    return container.store.history(run_id)


class ResumeAccepted(BaseModel):
    run_id: str
    status: str = "running"


@router.post("/runs/{run_id}/resume", status_code=202)
def resume_run(
    run_id: str, container: Container = Depends(get_container),
) -> ResumeAccepted:
    """Continue a durable (LangGraph) run from its last checkpoint. Returns 202
    and resumes in the background, just like a fresh run; poll GET /runs/{id}."""
    container.run_service.resume(run_id)
    return ResumeAccepted(run_id=run_id)


@router.websocket("/ws/feed")
async def feed_socket(websocket: WebSocket) -> None:
    container: Container = websocket.app.state.container
    broadcaster = container.broadcaster
    await websocket.accept()
    queue = broadcaster.subscribe()
    try:
        while True:
            event = await queue.get()
            await websocket.send_json(event.model_dump(by_alias=True))
    except (WebSocketDisconnect, asyncio.CancelledError):
        pass
    finally:
        broadcaster.unsubscribe(queue)
