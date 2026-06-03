"""GuardrailService policy in isolation — each check decides allow/deny for one
concern, so a routing change elsewhere can never weaken a safety rule unnoticed."""

from __future__ import annotations

import pytest
from tests.conftest import make_agent, make_result, tool_call

from yuno.application.guardrails import GuardrailService
from yuno.domain.enums import Autonomy
from yuno.domain.errors import ApprovalRequired, BlockedActionError, CostCapExceeded

guardrails = GuardrailService()


class TestBlockedActions:
    def test_blocks_when_tool_detail_matches_blocklist(self) -> None:
        agent = make_agent()  # blocked=["rm -rf"] by default
        with pytest.raises(BlockedActionError, match="rm -rf"):
            guardrails.check_tool_calls(agent, [tool_call(detail="rm -rf /var")])

    def test_allows_unrelated_tool_calls(self) -> None:
        agent = make_agent()
        guardrails.check_tool_calls(agent, [tool_call(detail="git status")])  # no raise


class TestCostCap:
    def test_raises_when_spend_exceeds_cap(self) -> None:
        agent = make_agent()  # cost_cap=8.0
        with pytest.raises(CostCapExceeded):
            guardrails.check_cost(agent, spent_so_far=8.01)

    def test_allows_spend_at_or_below_cap(self) -> None:
        agent = make_agent()
        guardrails.check_cost(agent, spent_so_far=8.0)  # boundary: allowed


class TestApprovalGate:
    def test_supervised_agent_needing_approval_is_blocked(self) -> None:
        agent = make_agent(autonomy=Autonomy.SUPERVISED)
        with pytest.raises(ApprovalRequired):
            guardrails.check_approval(agent, make_result(needs_approval=True))

    def test_autonomous_agent_may_proceed(self) -> None:
        agent = make_agent(autonomy=Autonomy.AUTONOMOUS)
        guardrails.check_approval(agent, make_result(needs_approval=True))  # no raise

    def test_manual_agent_pauses_on_a_tool_call_even_without_the_flag(self) -> None:
        # A MANUAL agent must not act on its own. Even if the model omits
        # needs_approval, any turn with real effects (a tool call) needs sign-off,
        # otherwise MANUAL would silently behave like SUPERVISED.
        agent = make_agent(autonomy=Autonomy.MANUAL)
        result = make_result(tool_calls=[tool_call(detail="git status")])
        with pytest.raises(ApprovalRequired):
            guardrails.check_approval(agent, result)

    def test_manual_agent_with_no_effects_may_proceed(self) -> None:
        # A pure-text turn with no tools and no flag has no effect to gate.
        agent = make_agent(autonomy=Autonomy.MANUAL)
        guardrails.check_approval(agent, make_result(output="just thinking"))  # no raise
