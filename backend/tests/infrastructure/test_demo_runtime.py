"""The DemoRuntime is the key-free runtime the deployed app uses by default, so it
must exercise the platform's headline routing — the reject→feedback loop and the
escalate branch — not just the happy path."""

from __future__ import annotations

from tests.conftest import make_agent

from yuno.application.ports import AgentRequest, AgentResult
from yuno.application.workflow_engine import RunResult, RunStatus, WorkflowEngine
from yuno.domain.enums import Verdict
from yuno.eval.seeds import SEED_AGENTS, SEED_WORKFLOWS
from yuno.infrastructure.demo_runtime import DemoRuntime
from yuno.infrastructure.fakes import (
    FrozenClock,
    InMemoryAgentRepository,
    InMemoryMessageStore,
    InMemoryWorkflowRepository,
)


def _run(runtime: DemoRuntime, *, role: str, inbox: str, run_id: str) -> AgentResult:
    agent = make_agent(id="a", role=role, tools=["shell"])
    return runtime.run_agent(AgentRequest(agent=agent, inbox=inbox, run_id=run_id))


def test_reviewer_rejects_first_then_approves_within_a_run() -> None:
    # Drives the Dev Environment reject→feedback→approve loop deterministically.
    runtime = DemoRuntime()
    first = _run(runtime, role="Reviewer", inbox="diff", run_id="r1")
    second = _run(runtime, role="Reviewer", inbox="diff", run_id="r1")
    assert first.verdict is Verdict.REJECTED
    assert second.verdict is Verdict.APPROVED


def test_reviewer_state_is_per_run() -> None:
    # A fresh run starts the reviewer over (rejects again), so runs are independent.
    runtime = DemoRuntime()
    _run(runtime, role="Reviewer", inbox="diff", run_id="r1")
    other = _run(runtime, role="Reviewer", inbox="diff", run_id="r2")
    assert other.verdict is Verdict.REJECTED


def test_hard_case_rejects_to_route_an_escalation() -> None:
    runtime = DemoRuntime()
    result = _run(runtime, role="Support", inbox="I want a refund for a double charge",
                  run_id="c1")
    assert result.verdict is Verdict.REJECTED


def test_ordinary_case_approves() -> None:
    runtime = DemoRuntime()
    result = _run(runtime, role="Support", inbox="how do I reset my password?", run_id="c2")
    assert result.verdict is Verdict.APPROVED


def test_demo_runtime_drives_headline_behaviours_through_the_engine() -> None:
    # End-to-end with the seeded workflows: the deployed default runtime must show
    # the feedback loop AND both condition branches a reviewer would want to demo.
    agents = InMemoryAgentRepository(SEED_AGENTS)
    workflows = InMemoryWorkflowRepository(SEED_WORKFLOWS)

    def run(workflow_id: str, trigger: str, run_id: str) -> RunResult:
        engine = WorkflowEngine(
            DemoRuntime(), agents, InMemoryMessageStore(), clock=FrozenClock()
        )
        return engine.execute(workflows.get(workflow_id), trigger, run_id=run_id)

    dev = run("dev", "push to branch", "d1")
    assert dev.status is RunStatus.COMPLETED
    assert dev.terminal == "Shipped to staging"
    assert dev.loop_count == 1  # the reject→feedback→approve loop fired once

    escalated = run("support", "I want a refund for a double charge", "s1")
    assert escalated.terminal == "Escalated to human"

    resolved = run("support", "how do I reset my password?", "s2")
    assert resolved.terminal == "Auto-resolved"
