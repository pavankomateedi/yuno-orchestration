"""A deterministic, key-free runtime so the app runs end-to-end out of the box.

Not for tests (that's ScriptedRuntime) and not the real thing (that's
OpenClawRuntime) — it lets a fresh `pip install` + run produce a working
multi-agent demo without model API keys.

Unlike a trivial always-approve stub, this drives the *interesting* routing so a
live demo actually shows the platform's headline behaviours:

- A **reviewer** rejects on its first turn of a run, then approves — exercising
  the Dev Environment reject→feedback→approve→ship loop (`loop_count == 1`).
- A turn whose inbound text reads like a hard case (billing/refund/outage/…)
  returns a rejecting verdict, so a triage condition routes to its escalate
  branch; otherwise it approves and auto-resolves.

All decisions are a pure function of (role, inbox, per-run turn count), so runs
stay deterministic and key-free. Set `YUNO_RUNTIME=openclaw` for real execution.
"""

from __future__ import annotations

from collections import defaultdict

from yuno.application.ports import AgentRequest, AgentResult, ToolCall
from yuno.domain.enums import Verdict

# Words that make an inbound message a "hard" case a concierge should escalate.
_ESCALATION_HINTS = (
    "refund", "charge", "billing", "bill", "cancel", "outage", "down",
    "lawsuit", "angry", "complaint", "double", "duplicate",
)


def _looks_like_escalation(text: str) -> bool:
    lowered = text.lower()
    return any(hint in lowered for hint in _ESCALATION_HINTS)


class DemoRuntime:
    def __init__(self) -> None:
        # Per-run count of how many times a reviewer has acted, so the first
        # review of a run rejects (driving one feedback loop) and the next approves.
        self._reviewer_turns: dict[str, int] = defaultdict(int)

    def run_agent(self, request: AgentRequest) -> AgentResult:
        agent = request.agent
        verdict = self._decide(request)

        first_tool = agent.tools[0] if agent.tools else None
        tool_calls = (
            [ToolCall(tool=first_tool, detail="demo run", tokens=120, cost=0.002)]
            if first_tool
            else []
        )
        return AgentResult(
            output=f"[{agent.name}] handled: {request.inbox[:80]}",
            verdict=verdict,
            tokens=600,
            cost=0.009,
            tool_calls=tool_calls,
        )

    def _decide(self, request: AgentRequest) -> Verdict:
        role = request.agent.role.lower()
        if "review" in role:
            seen = self._reviewer_turns[request.run_id]
            self._reviewer_turns[request.run_id] = seen + 1
            return Verdict.REJECTED if seen == 0 else Verdict.APPROVED
        if _looks_like_escalation(request.inbox):
            return Verdict.REJECTED  # routes a condition to its escalate (bad) branch
        return Verdict.APPROVED
