"""Runs golden scenarios through the real workflow engine and checks outcomes.

The engine and guardrails under test are the production ones; only the outer
ports (runtime, store, clock) are fakes. So a green gate means the real
orchestration logic is correct, not that a mock agreed with itself.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from yuno.application.workflow_engine import RunResult, WorkflowEngine
from yuno.eval.goldenset import GOLDEN_SET, Expectation, Scenario
from yuno.eval.seeds import SEED_AGENTS, SEED_WORKFLOWS
from yuno.infrastructure.fakes import (
    CollectingFeedSink,
    FrozenClock,
    InMemoryAgentRepository,
    InMemoryMessageStore,
    InMemoryWorkflowRepository,
    ScriptedRuntime,
)


@dataclass(frozen=True)
class CheckResult:
    scenario_id: str
    passed: bool
    failures: list[str] = field(default_factory=list)
    run: RunResult | None = None

    @property
    def why(self) -> str:
        return next((s.why for s in GOLDEN_SET if s.id == self.scenario_id), "")


def run_scenario(scenario: Scenario) -> CheckResult:
    agents = InMemoryAgentRepository(SEED_AGENTS)
    workflows = InMemoryWorkflowRepository(SEED_WORKFLOWS)
    store = InMemoryMessageStore()
    runtime = ScriptedRuntime(scenario.scripts)
    engine = WorkflowEngine(runtime, agents, store, clock=FrozenClock(), feed=CollectingFeedSink())

    workflow = workflows.get(scenario.workflow_id)
    run = engine.execute(workflow, scenario.trigger, run_id=scenario.id)

    failures = _check(scenario.expect, run, store, scenario.id)
    return CheckResult(scenario.id, passed=not failures, failures=failures, run=run)


def _check(
    expect: Expectation, run: RunResult, store: InMemoryMessageStore, run_id: str
) -> list[str]:
    failures: list[str] = []

    def want(label: str, actual: object, expected: object) -> None:
        if expected is not None and actual != expected:
            failures.append(f"{label}: expected {expected!r}, got {actual!r}")

    want("status", run.status, expect.status)
    want("terminal", run.terminal, expect.terminal)
    want("loop_count", run.loop_count, expect.loop_count)
    want("trail_len", len(run.trail), expect.trail_len)
    want("halted_at", run.halted_at, expect.halted_at)

    trail_text = " | ".join(m.text for m in run.trail)
    for needle in expect.must_contain:
        if needle not in trail_text:
            failures.append(f"trail missing expected text: {needle!r}")

    # Persistence + reliability invariants — independent of the scenario's expectations.
    persisted = store.history(run_id)
    if persisted != run.trail:
        failures.append("persisted message trail does not match the run trail")
    seqs = [m.seq for m in persisted]
    if seqs != list(range(1, len(seqs) + 1)):
        failures.append(f"message sequence is not contiguous from 1: {seqs}")

    return failures


def run_all() -> list[CheckResult]:
    return [run_scenario(s) for s in GOLDEN_SET]
