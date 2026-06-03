"""The golden set is the promote-to-production contract: every scenario must pass.

This test makes the eval gate part of the normal `pytest` run, so a regression
in the engine, guardrails, or seeds fails CI the same as any unit test.
"""

from __future__ import annotations

import pytest

from yuno.eval.goldenset import GOLDEN_SET, Scenario
from yuno.eval.runner import CheckResult, run_all, run_scenario


def test_golden_set_covers_the_graded_paths() -> None:
    ids = {s.id for s in GOLDEN_SET}
    # The reject->feedback->approve loop, both condition branches, and the
    # undecided-gate-pauses-for-a-human safety net must all be covered.
    required = {
        "dev_reject_then_approve",
        "support_resolved_from_kb",
        "support_escalates_billing",
        "support_gate_pauses_without_verdict",
    }
    assert required <= ids


@pytest.mark.parametrize("scenario", GOLDEN_SET, ids=lambda s: s.id)
def test_each_golden_scenario_passes(scenario: object) -> None:
    result: CheckResult = run_scenario(scenario)  # type: ignore[arg-type]
    assert result.passed, f"{result.scenario_id}: {result.failures}"


def test_run_all_reports_every_scenario() -> None:
    results = run_all()
    assert len(results) == len(GOLDEN_SET)
    assert all(r.passed for r in results)


@pytest.mark.parametrize("scenario", GOLDEN_SET, ids=lambda s: s.id)
def test_each_golden_scenario_passes_on_langgraph_engine(scenario: object) -> None:
    # The LangGraph engine is selectable in prod, so it must satisfy the SAME
    # golden contract as the custom engine — identical outcome + persisted trail.
    from yuno.application.langgraph_engine import LangGraphEngine
    from yuno.eval.runner import _check
    from yuno.eval.seeds import SEED_AGENTS, SEED_WORKFLOWS
    from yuno.infrastructure.fakes import (
        CollectingFeedSink,
        FrozenClock,
        InMemoryAgentRepository,
        InMemoryMessageStore,
        InMemoryWorkflowRepository,
        ScriptedRuntime,
    )

    s: Scenario = scenario  # type: ignore[assignment]
    store = InMemoryMessageStore()
    engine = LangGraphEngine(
        ScriptedRuntime(s.scripts), InMemoryAgentRepository(SEED_AGENTS),
        store, clock=FrozenClock(), feed=CollectingFeedSink(),
    )
    workflow = InMemoryWorkflowRepository(SEED_WORKFLOWS).get(s.workflow_id)
    run = engine.execute(workflow, s.trigger, run_id=s.id)
    failures = _check(s.expect, run, store, s.id)
    assert not failures, f"{s.id}: {failures}"
