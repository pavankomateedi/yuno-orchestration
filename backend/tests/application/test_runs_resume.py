"""Durable resume: a LangGraph run that crashes mid-flight continues from its
last checkpoint instead of restarting — the whole point of the second engine.

Also pins the contract that resume is only offered when the engine can actually
honour it: the custom engine keeps no checkpoint, so a resume request against it
must fail loudly rather than silently kick off a brand-new run.
"""

from __future__ import annotations

import pytest

from yuno.application.langgraph_engine import LangGraphEngine
from yuno.application.ports import AgentRequest, AgentResult
from yuno.application.runs import RunService, RunStatus
from yuno.domain.enums import Verdict
from yuno.domain.errors import ValidationError
from yuno.eval.goldenset import result
from yuno.eval.seeds import SEED_AGENTS, SEED_WORKFLOWS
from yuno.infrastructure.fakes import (
    CollectingFeedSink,
    FrozenClock,
    InMemoryAgentRepository,
    InMemoryMessageStore,
    InMemoryRunStore,
    InMemoryWorkflowRepository,
    ScriptedRuntime,
)


class _FlakyOnce:
    """Wraps a runtime and raises a (non-domain) transient error the first time a
    given agent runs — standing in for a timeout/process kill mid-node. The inner
    script is untouched on the failed call, so the real result is served on retry."""

    def __init__(self, inner: ScriptedRuntime, fail_agent: str) -> None:
        self._inner = inner
        self._fail_agent = fail_agent
        self._tripped = False

    def run_agent(self, request: AgentRequest) -> AgentResult:
        if request.agent.id == self._fail_agent and not self._tripped:
            self._tripped = True
            raise RuntimeError("simulated transient crash (timeout)")
        return self._inner.run_agent(request)


def _dev_engine(runtime: object) -> LangGraphEngine:
    from langgraph.checkpoint.memory import InMemorySaver

    return LangGraphEngine(
        runtime,  # type: ignore[arg-type]
        InMemoryAgentRepository(SEED_AGENTS),
        InMemoryMessageStore(),
        clock=FrozenClock(),
        feed=CollectingFeedSink(),
        checkpointer=InMemorySaver(),  # one saver, reused by execute() then resume()
    )


def test_resume_continues_a_crashed_run_from_its_checkpoint() -> None:
    scripts = {
        "atlas": [result("Diff ready: one-line typo fix", tokens=400, cost=0.006)],
        "sentry": [result("Approved.", verdict=Verdict.APPROVED, tokens=600, cost=0.009)],
        "vector": [result("Shipped to staging.", tokens=800, cost=0.012,
                          tool=("docker", "deploy staging"))],
    }
    runtime = _FlakyOnce(ScriptedRuntime(scripts), fail_agent="sentry")
    engine = _dev_engine(runtime)
    workflow = InMemoryWorkflowRepository(SEED_WORKFLOWS).get("dev")

    # First attempt dies inside Sentry's node — the error propagates out (it is not
    # a domain halt), so LangGraph never checkpoints that node.
    with pytest.raises(RuntimeError):
        engine.execute(workflow, "Push to feature/typo-fix", run_id="run-crash")

    # Resume re-invokes from the last good checkpoint (Atlas done); Sentry retries,
    # succeeds, and the run reaches the terminal — without re-running from the top.
    resumed = engine.resume(workflow, run_id="run-crash")
    assert resumed.status is RunStatus.COMPLETED
    assert resumed.terminal == "Shipped to staging"


def test_resume_is_rejected_when_engine_keeps_no_checkpoint() -> None:
    # Default (custom) engine: resume cannot be honoured, so it must fail loudly.
    runs = InMemoryRunStore()
    runs.mark_running("run-1", "dev", "12:00:00")
    service = RunService(
        workflows=InMemoryWorkflowRepository(SEED_WORKFLOWS),
        agents=InMemoryAgentRepository(SEED_AGENTS),
        store=InMemoryMessageStore(),
        runs=runs,
        runtime=ScriptedRuntime({}),
        clock=FrozenClock(),
    )
    with pytest.raises(ValidationError, match="does not support resume"):
        service.resume("run-1")
