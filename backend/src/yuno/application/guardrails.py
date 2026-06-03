"""Guardrail enforcement — the safety boundary around every agent turn.

Pure policy: given an agent and what it tried to do, decide whether to allow it.
Kept separate from the workflow engine so the *why it's safe* logic is testable
on its own and can't be diluted by routing concerns (clean-code: one reason to
change)."""

from __future__ import annotations

from yuno.application.ports import AgentResult, ToolCall
from yuno.domain.enums import Autonomy
from yuno.domain.errors import ApprovalRequired, BlockedActionError, CostCapExceeded
from yuno.domain.models import Agent


class GuardrailService:
    def check_tool_calls(self, agent: Agent, tool_calls: list[ToolCall]) -> None:
        """Refuse any tool call matching the agent's blocked-actions list.

        We test both the tool id and its concrete detail (the actual command/
        argument), because blocked entries are written against intent
        ("force-push to main", "deploy to prod without approval") not tool ids.
        """
        for call in tool_calls:
            for candidate in (call.tool, call.detail):
                if candidate and agent.guardrails.is_blocked(candidate):
                    raise BlockedActionError(
                        f"{agent.name} attempted a blocked action: {candidate!r}"
                    )

    def check_cost(self, agent: Agent, spent_so_far: float) -> None:
        if spent_so_far > agent.guardrails.cost_cap:
            raise CostCapExceeded(
                f"{agent.name} spent ${spent_so_far:.2f}, over its "
                f"${agent.guardrails.cost_cap:.2f} cap"
            )

    def check_approval(self, agent: Agent, result: AgentResult) -> None:
        """Decide whether a turn needs human sign-off before its effects are kept.

        The gate keys on the agent's configured autonomy, not solely on a
        model-supplied flag (which a turn may simply omit):
        - AUTONOMOUS: proceeds freely.
        - SUPERVISED: pauses when the turn flags a privileged action.
        - MANUAL: pauses for any turn with real effects (a tool call or a flagged
          action) — a manual agent must not act on its own, even if the model
          forgot to set ``needs_approval``.
        """
        if agent.autonomy is Autonomy.AUTONOMOUS:
            return

        privileged = result.needs_approval
        if agent.autonomy is Autonomy.MANUAL:
            privileged = privileged or bool(result.tool_calls)

        if privileged:
            raise ApprovalRequired(
                f"{agent.name} requires approval before: {result.output!r}"
            )
