"""Workflow engine mechanics: routing, persistence, and loop safety. Guardrail
*policy* is tested in test_guardrails / the security suite; here we prove the
graph walk and the message trail are correct."""

from __future__ import annotations

from tests.conftest import linear_workflow, make_agent, make_engine, make_result

from yuno.application.workflow_engine import RunStatus
from yuno.domain.enums import EdgeTone, NodeKind, Verdict
from yuno.domain.models import Workflow, WorkflowEdge, WorkflowNode


def _branching_workflow() -> Workflow:
    """trigger -> reviewer -> [gate] -> ok:approved-output / bad:rejected-output."""
    return Workflow(
        id="br", name="Branch", nodes=[
            WorkflowNode(id="t", kind=NodeKind.TRIGGER, label="go"),
            WorkflowNode(id="rev", kind=NodeKind.AGENT, agent="atlas"),
            WorkflowNode(id="g", kind=NodeKind.CONDITION, label="ok?"),
            WorkflowNode(id="yes", kind=NodeKind.OUTPUT, label="Approved out"),
            WorkflowNode(id="no", kind=NodeKind.OUTPUT, label="Rejected out"),
        ], edges=[
            WorkflowEdge.link("t", "rev"),
            WorkflowEdge.link("rev", "g"),
            WorkflowEdge.link("g", "yes", label="ok", tone=EdgeTone.OK),
            WorkflowEdge.link("g", "no", label="no", tone=EdgeTone.BAD),
        ],
    )


class TestLinearRun:
    def test_completes_and_reaches_output(self) -> None:
        engine, _ = make_engine([make_agent()], {"atlas": [make_result("done")]})
        run = engine.execute(linear_workflow(), "go", run_id="r1")
        assert run.status is RunStatus.COMPLETED
        assert run.terminal == "Done"

    def test_persists_full_trail_in_order(self) -> None:
        engine, store = make_engine([make_agent()], {"atlas": [make_result("diff")]})
        run = engine.execute(linear_workflow(), "go", run_id="r1")
        # trigger->atlas, then atlas->output: two persisted handoffs.
        assert [(m.from_, m.to, m.text) for m in run.trail] == [
            ("t", "atlas", "go"),
            ("atlas", "out", "diff"),
        ]
        assert store.history("r1") == run.trail

    def test_accumulates_cost_and_tokens(self) -> None:
        engine, _ = make_engine([make_agent()], {"atlas": [make_result(tokens=500, cost=0.05)]})
        run = engine.execute(linear_workflow(), "go", run_id="r1")
        assert run.total_tokens == 500
        assert run.total_cost == 0.05

    def test_emits_feed_events(self) -> None:
        engine, _ = make_engine([make_agent()], {"atlas": [make_result("x")]})
        run = engine.execute(linear_workflow(), "go", run_id="r1")
        assert [e.kind for e in run.feed] == ["msg", "msg"]


class TestConditionRouting:
    def test_approved_verdict_takes_ok_edge(self) -> None:
        engine, _ = make_engine(
            [make_agent()], {"atlas": [make_result("looks good", verdict=Verdict.APPROVED)]}
        )
        run = engine.execute(_branching_workflow(), "go", run_id="r1")
        assert run.terminal == "Approved out"

    def test_rejected_verdict_takes_bad_edge(self) -> None:
        engine, _ = make_engine(
            [make_agent()], {"atlas": [make_result("nope", verdict=Verdict.REJECTED)]}
        )
        run = engine.execute(_branching_workflow(), "go", run_id="r1")
        assert run.terminal == "Rejected out"

    def test_condition_without_verdict_pauses_for_manual_approval(self) -> None:
        # A decision gate must NOT auto-pick a branch when the agent gave no
        # verdict/route — that would silently auto-approve. It pauses for a human.
        engine, _ = make_engine([make_agent()], {"atlas": [make_result("no verdict")]})
        run = engine.execute(_branching_workflow(), "go", run_id="r1")
        assert run.status is RunStatus.NEEDS_APPROVAL
        assert run.terminal is None
        assert run.halted_at == "g"  # the condition node id


class TestFeedbackLoopSafety:
    def test_loop_that_never_converges_hits_step_budget(self) -> None:
        # An always-reject reviewer would loop coder<->reviewer forever; the step
        # budget must stop it and FAIL loudly rather than hang.
        rejecting = Workflow(
            id="loop", name="Loop", nodes=[
                WorkflowNode(id="t", kind=NodeKind.TRIGGER, label="go"),
                WorkflowNode(id="a", kind=NodeKind.AGENT, agent="atlas"),
                WorkflowNode(id="g", kind=NodeKind.CONDITION, label="ok?"),
                WorkflowNode(id="out", kind=NodeKind.OUTPUT, label="done"),
            ], edges=[
                WorkflowEdge.link("t", "a"),
                WorkflowEdge.link("a", "g"),
                WorkflowEdge.link("g", "a", tone=EdgeTone.BAD, loop=True),
                WorkflowEdge.link("g", "out", tone=EdgeTone.OK),
            ],
        )
        # Script enough rejections to exceed the budget without running dry.
        engine, _ = make_engine(
            [make_agent()],
            {"atlas": [make_result("nope", verdict=Verdict.REJECTED)] * 40},
            step_budget=8,
        )
        run = engine.execute(rejecting, "go", run_id="r1")
        assert run.status is RunStatus.FAILED
        assert run.error and "did not converge" in run.error
