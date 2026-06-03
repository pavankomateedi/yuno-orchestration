"""Run execution use case + the RunStore port.

Wraps the WorkflowEngine to load the workflow, execute it with the configured
runtime, and persist a run summary for execution history. The full message trail
is persisted by the engine via MessageStore; this records the run outcome.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from typing import Protocol, runtime_checkable

from pydantic import BaseModel

from yuno.application.ports import (
    AgentRepository,
    Clock,
    FeedSink,
    MessageStore,
    Runtime,
    WorkflowRepository,
)
from yuno.application.workflow_engine import RunResult, RunStatus, WorkflowEngine
from yuno.domain.errors import NotFoundError, ValidationError
from yuno.domain.models import Workflow

logger = logging.getLogger(__name__)


class RunSummary(BaseModel):
    run_id: str
    workflow_id: str
    status: str
    terminal: str | None = None
    loop_count: int = 0
    steps: int = 0
    total_tokens: int = 0
    total_cost: float = 0.0
    error: str | None = None
    started_at: str = ""


@runtime_checkable
class RunStore(Protocol):
    def save(self, run: RunResult, started_at: str) -> None: ...
    def get(self, run_id: str) -> RunSummary | None: ...
    def list(self) -> list[RunSummary]: ...
    # Record a RUNNING placeholder so an async run is immediately pollable.
    def mark_running(self, run_id: str, workflow_id: str, started_at: str) -> None: ...


# A WorkflowEngine-shaped object: execute(workflow, trigger_text, run_id) -> RunResult.
@runtime_checkable
class Engine(Protocol):
    def execute(self, workflow: Workflow, trigger_text: str, run_id: str) -> RunResult: ...


# A durable engine that can continue a checkpointed run from where it stopped.
# Only the LangGraph engine (with a checkpointer) implements this.
@runtime_checkable
class ResumableEngine(Protocol):
    def resume(self, workflow: Workflow, run_id: str) -> RunResult: ...


class RunService:
    def __init__(
        self,
        workflows: WorkflowRepository,
        agents: AgentRepository,
        store: MessageStore,
        runs: RunStore,
        runtime: Runtime,
        clock: Clock,
        feed: FeedSink | None = None,
        engine_factory: Callable[[], Engine] | None = None,
    ) -> None:
        self._workflows = workflows
        self._agents = agents
        self._store = store
        self._runs = runs
        self._runtime = runtime
        self._clock = clock
        self._feed = feed
        # Lets the container inject LangGraphEngine; defaults to the custom engine.
        self._engine_factory: Callable[[], Engine] = engine_factory or self._default_engine

    def _default_engine(self) -> Engine:
        return WorkflowEngine(
            runtime=self._runtime, agents=self._agents, store=self._store,
            clock=self._clock, feed=self._feed,
        )

    def run(self, workflow_id: str, trigger_text: str, run_id: str) -> RunResult:
        """Synchronous run — used by tests and the channel path (single agent)."""
        workflow = self._workflows.get(workflow_id)  # raises NotFoundError
        result = self._engine_factory().execute(workflow, trigger_text, run_id=run_id)
        self._runs.save(result, started_at=self._clock.timestamp())
        return result

    def start(self, workflow_id: str, trigger_text: str, run_id: str) -> threading.Thread:
        """Async run: validate + record RUNNING immediately, then execute in a
        background thread. Returns the thread (tests join it). The HTTP caller
        returns the run_id at once — no request blocks on a multi-agent run, so
        CloudFront/ALB never time out (the 504 fix). Progress streams over the WS
        feed; final state lands in the RunStore for polling."""
        workflow = self._workflows.get(workflow_id)  # raises NotFoundError up front
        self._runs.mark_running(run_id, workflow_id, self._clock.timestamp())

        def _execute() -> None:
            try:
                result = self._engine_factory().execute(workflow, trigger_text, run_id=run_id)
                self._runs.save(result, started_at=self._clock.timestamp())
            except Exception:
                logger.exception("async run %s failed", run_id)
                self._runs.save(
                    RunResult(run_id=run_id, workflow_id=workflow_id,
                              status=RunStatus.FAILED, error="run crashed"),
                    started_at=self._clock.timestamp(),
                )

        thread = threading.Thread(target=_execute, name=f"run-{run_id}", daemon=True)
        thread.start()
        return thread

    def resume(self, run_id: str) -> threading.Thread:
        """Continue a durable run from its last checkpoint (timeout/crash recovery).

        Requires the LangGraph engine — its checkpointer holds the run state. The
        custom engine keeps no checkpoint, so resume is rejected up front rather
        than silently starting a fresh run."""
        summary = self._runs.get(run_id)
        if summary is None:
            raise NotFoundError(f"run {run_id!r} not found")
        engine = self._engine_factory()
        if not isinstance(engine, ResumableEngine):
            raise ValidationError(
                "the configured engine does not support resume; set YUNO_ENGINE=langgraph",
            )
        workflow = self._workflows.get(summary.workflow_id)  # raises NotFoundError
        self._runs.mark_running(run_id, summary.workflow_id, self._clock.timestamp())

        def _execute() -> None:
            try:
                result = engine.resume(workflow, run_id)
                self._runs.save(result, started_at=self._clock.timestamp())
            except Exception:
                logger.exception("resume of run %s failed", run_id)
                self._runs.save(
                    RunResult(run_id=run_id, workflow_id=summary.workflow_id,
                              status=RunStatus.FAILED, error="resume crashed"),
                    started_at=self._clock.timestamp(),
                )

        thread = threading.Thread(target=_execute, name=f"resume-{run_id}", daemon=True)
        thread.start()
        return thread
