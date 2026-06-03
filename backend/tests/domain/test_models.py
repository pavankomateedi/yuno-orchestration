"""Domain invariants — an invalid agent or workflow must be impossible to build.
These encode *why* each rule exists, not just that validation fires."""

from __future__ import annotations

import pytest
from pydantic import ValidationError
from tests.conftest import make_agent

from yuno.domain.enums import NodeKind
from yuno.domain.models import Guardrails, Workflow, WorkflowEdge, WorkflowNode


class TestGuardrails:
    def test_cost_cap_must_be_positive(self) -> None:
        # A non-positive cap would mean "spend nothing" or "spend negative" — never
        # a valid budget, so it must be rejected at construction.
        with pytest.raises(ValidationError):
            Guardrails(cost_cap=0)

    @pytest.mark.parametrize(
        ("blocked", "action", "expected"),
        [
            (["rm -rf"], "rm -rf /tmp", True),      # substring: blocks the dangerous prefix
            (["force-push to main"], "git push", False),
            (["issue refunds"], "Issue Refunds now", True),  # case-insensitive
            ([], "anything", False),
        ],
    )
    def test_is_blocked_matches_intent(
        self, blocked: list[str], action: str, expected: bool
    ) -> None:
        assert Guardrails(cost_cap=1.0, blocked=blocked).is_blocked(action) is expected


class TestAgent:
    def test_rejects_unknown_tool_ids(self) -> None:
        # The runtime can only execute tools it knows; an unknown id is a config
        # error that must surface at creation, not at run time.
        with pytest.raises(ValidationError, match="unknown tool"):
            make_agent(tools=["shell", "teleport"])

    @pytest.mark.parametrize("field", ["name", "role", "prompt"])
    def test_rejects_blank_required_text(self, field: str) -> None:
        with pytest.raises(ValidationError):
            make_agent(**{field: "   "})

    def test_may_use_tool_reflects_grant(self) -> None:
        agent = make_agent(tools=["shell", "git"])
        assert agent.may_use_tool("git") is True
        assert agent.may_use_tool("docker") is False


class TestWorkflowGraph:
    def _node(self, node_id: str, kind: NodeKind, agent: str | None = None) -> WorkflowNode:
        return WorkflowNode(id=node_id, kind=kind, agent=agent, label=node_id)

    def test_requires_exactly_one_trigger(self) -> None:
        with pytest.raises(ValidationError, match="exactly one trigger"):
            Workflow(
                id="w", name="w",
                nodes=[self._node("o", NodeKind.OUTPUT)],
                edges=[],
            )

    def test_requires_an_output(self) -> None:
        with pytest.raises(ValidationError, match="at least one output"):
            Workflow(
                id="w", name="w",
                nodes=[self._node("t", NodeKind.TRIGGER)],
                edges=[],
            )

    def test_rejects_edge_to_unknown_node(self) -> None:
        with pytest.raises(ValidationError, match="unknown node"):
            Workflow(
                id="w", name="w",
                nodes=[self._node("t", NodeKind.TRIGGER), self._node("o", NodeKind.OUTPUT)],
                edges=[WorkflowEdge.link("t", "ghost")],
            )

    def test_agent_node_must_reference_an_agent(self) -> None:
        with pytest.raises(ValidationError, match="must reference an agent"):
            WorkflowNode(id="a", kind=NodeKind.AGENT)

    def test_edge_from_alias_is_accepted(self) -> None:
        # The wire/JSON form uses "from"; the alias must populate from_.
        edge = WorkflowEdge.model_validate({"from": "a", "to": "b"})
        assert edge.from_ == "a"
        assert edge.to == "b"
