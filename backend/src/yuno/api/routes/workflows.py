"""Workflow read + run endpoints.

Runs are ASYNC: POST returns a run_id immediately and the multi-agent graph
executes in a background thread. This is what lets long multi-agent runs work
behind CloudFront/ALB (a synchronous run can exceed the 30s origin timeout → 504).
Progress streams over the WebSocket feed; final state is polled via GET /runs/{id}.
"""

from __future__ import annotations

from uuid import uuid4

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from yuno.api.container import Container
from yuno.api.deps import get_container
from yuno.domain.models import Workflow

router = APIRouter(prefix="/workflows", tags=["workflows"])


class RunRequest(BaseModel):
    trigger: str = "Manual run"


class RunAccepted(BaseModel):
    run_id: str
    status: str = "running"


@router.get("")
def list_workflows(container: Container = Depends(get_container)) -> list[Workflow]:
    return container.workflows.list()


@router.get("/{workflow_id}")
def get_workflow(workflow_id: str, container: Container = Depends(get_container)) -> Workflow:
    return container.workflows.get(workflow_id)


@router.post("/{workflow_id}/run", status_code=202)
def run_workflow(
    workflow_id: str,
    body: RunRequest,
    container: Container = Depends(get_container),
) -> RunAccepted:
    """Kick off a run and return its id at once (202). The run executes in the
    background; watch it via the WS feed and GET /runs/{run_id}."""
    run_id = uuid4().hex
    container.run_service.start(workflow_id, body.trigger, run_id)
    return RunAccepted(run_id=run_id)
