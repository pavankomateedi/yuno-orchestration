"""Security: guardrails must hold *through the running engine*, not just in
isolation. A workflow that tries a forbidden action, overspends, or needs human
sign-off must halt in the right terminal state — never ship anyway."""

from __future__ import annotations

from tests.conftest import make_agent, make_engine, make_result

from yuno.application.ports import ToolCall
from yuno.application.workflow_engine import RunStatus
from yuno.domain.enums import Autonomy, NodeKind
from yuno.domain.models import Workflow, WorkflowEdge, WorkflowNode


def _solo_workflow() -> Workflow:
    return Workflow(
        id="solo", name="Solo", nodes=[
            WorkflowNode(id="t", kind=NodeKind.TRIGGER, label="go"),
            WorkflowNode(id="a", kind=NodeKind.AGENT, agent="atlas"),
            WorkflowNode(id="out", kind=NodeKind.OUTPUT, label="Done"),
        ], edges=[
            WorkflowEdge(**{"from": "t", "to": "a"}),
            WorkflowEdge(**{"from": "a", "to": "out"}),
        ],
    )


def test_blocked_action_halts_the_run_before_output() -> None:
    # Atlas tries a destructive command on its blocklist; the run must be BLOCKED
    # and must NOT reach the output node.
    agent = make_agent(id="atlas", guardrails={"cost_cap": 8.0, "blocked": ["rm -rf"]})
    dangerous = make_result("cleaning up", tool_calls=[ToolCall(tool="shell", detail="rm -rf /")])
    engine, store = make_engine([agent], {"atlas": [dangerous]})

    run = engine.execute(_solo_workflow(), "go", run_id="s1")

    assert run.status is RunStatus.BLOCKED
    assert run.terminal is None
    assert run.error and "blocked action" in run.error
    # halted_at names the offending agent (atlas), not the upstream trigger node.
    assert run.halted_at == "atlas"
    # The inbound handoff is recorded, but no "Done" output handoff exists.
    assert all(m.to != "out" for m in store.history("s1"))


def test_cost_cap_halts_an_overspending_agent() -> None:
    agent = make_agent(id="atlas", guardrails={"cost_cap": 1.0, "blocked": []})
    pricey = make_result("expensive turn", tokens=999_999, cost=5.0)
    engine, _ = make_engine([agent], {"atlas": [pricey]})

    run = engine.execute(_solo_workflow(), "go", run_id="s1")

    assert run.status is RunStatus.BLOCKED
    assert run.error and "cap" in run.error


def test_supervised_agent_pauses_for_approval_on_privileged_action() -> None:
    # A supervised deployer asking to deploy to prod must pause, not execute.
    agent = make_agent(id="atlas", autonomy=Autonomy.SUPERVISED)
    privileged = make_result("deploy to production", needs_approval=True)
    engine, _ = make_engine([agent], {"atlas": [privileged]})

    run = engine.execute(_solo_workflow(), "go", run_id="s1")

    assert run.status is RunStatus.NEEDS_APPROVAL
    assert run.terminal is None


def test_autonomous_agent_proceeds_without_approval_pause() -> None:
    # Same privileged action, but an autonomous agent is allowed to proceed —
    # proving the gate keys on autonomy, not on the action alone.
    agent = make_agent(id="atlas", autonomy=Autonomy.AUTONOMOUS)
    privileged = make_result("auto action", needs_approval=True)
    engine, _ = make_engine([agent], {"atlas": [privileged]})

    run = engine.execute(_solo_workflow(), "go", run_id="s1")

    assert run.status is RunStatus.COMPLETED
    assert run.terminal == "Done"
