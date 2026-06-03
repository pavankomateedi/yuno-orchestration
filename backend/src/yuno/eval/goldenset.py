"""The golden set — declarative scenarios with expected outcomes.

Each scenario scripts the runtime (what every agent returns, turn by turn) and
states the outcome the workflow engine must reach. These are the regression
contract: the gate fails if any scenario drifts. Scenarios deliberately cover
the graded critical paths — the reject→feedback→approve loop, both branches of a
condition, and a multi-stage research loop that exits after looping once.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from yuno.application.ports import AgentResult, ToolCall
from yuno.application.workflow_engine import RunStatus
from yuno.domain.enums import Verdict


def result(
    output: str,
    *,
    verdict: Verdict | None = None,
    route: str | None = None,
    tokens: int = 0,
    cost: float = 0.0,
    needs_approval: bool = False,
    tool: tuple[str, str] | None = None,
) -> AgentResult:
    calls = [ToolCall(tool=tool[0], detail=tool[1], tokens=tokens, cost=cost)] if tool else []
    return AgentResult(
        output=output, verdict=verdict, route=route, tokens=tokens, cost=cost,
        needs_approval=needs_approval, tool_calls=calls,
    )


@dataclass(frozen=True)
class Expectation:
    status: RunStatus
    terminal: str | None = None
    loop_count: int | None = None
    trail_len: int | None = None
    must_contain: tuple[str, ...] = ()   # substrings that must appear somewhere in the trail
    halted_at: str | None = None


@dataclass(frozen=True)
class Scenario:
    id: str
    why: str                              # the business reason this case matters
    workflow_id: str
    trigger: str
    scripts: dict[str, list[AgentResult]]
    expect: Expectation = field(default=Expectation(status=RunStatus.COMPLETED))


GOLDEN_SET: list[Scenario] = [
    Scenario(
        id="dev_reject_then_approve",
        why="The PRD reference loop: a reject must route feedback back to the coder, "
        "and a later approval must ship — proving conditional routing + feedback is real.",
        workflow_id="dev",
        trigger="Push to feature/config-loader",
        scripts={
            "atlas": [
                result("Diff ready: config loader + tests (+118/-12)", tokens=2210, cost=0.033,
                       tool=("shell", "pnpm test · 24 passed")),
                result("Revised diff: added empty-file test case", tokens=1900, cost=0.029,
                       tool=("shell", "pnpm test · 25 passed")),
            ],
            "sentry": [
                result("Rejected: parseConfig lacks an empty-file test. Add it and re-submit.",
                       verdict=Verdict.REJECTED, tokens=1840, cost=0.028,
                       tool=("lint", "2 warnings")),
                result("Approved: correctness, tests, and style all pass.",
                       verdict=Verdict.APPROVED, tokens=1500, cost=0.022,
                       tool=("lint", "0 warnings")),
            ],
            "vector": [
                result("Shipped to staging (yuno-stg), smoke suite green.", tokens=900, cost=0.014,
                       tool=("docker", "deploy staging")),
            ],
        },
        expect=Expectation(
            status=RunStatus.COMPLETED, terminal="Shipped to staging", loop_count=1, trail_len=6,
            must_contain=("Rejected: parseConfig", "Shipped to staging"),
        ),
    ),
    Scenario(
        id="dev_approve_first_try",
        why="The loop is data-driven, not mandatory: a clean diff must ship without ever "
        "looping back. Guards against hardcoding the rejection path.",
        workflow_id="dev",
        trigger="Push to feature/typo-fix",
        scripts={
            "atlas": [result("Diff ready: one-line typo fix", tokens=400, cost=0.006)],
            "sentry": [result("Approved.", verdict=Verdict.APPROVED, tokens=600, cost=0.009)],
            "vector": [result("Shipped to staging.", tokens=800, cost=0.012,
                               tool=("docker", "deploy staging"))],
        },
        expect=Expectation(
            status=RunStatus.COMPLETED, terminal="Shipped to staging", loop_count=0, trail_len=4,
        ),
    ),
    Scenario(
        id="research_loops_once_then_briefs",
        why="A multi-stage research pipeline must dispatch a data ask, consume the figures via "
        "a loop edge, then exit to the brief — an ok-toned (non-rejection) feedback loop.",
        workflow_id="research",
        trigger="/research leading open-source agent runtimes in 2026",
        scripts={
            "iris": [
                result("Decomposed; need usage figures.", route="data ask", tokens=1120, cost=0.017,
                       tool=("web_search", "6 sources retrieved")),
                result("Cited brief ready — 6 sources, 3 low-confidence.", route="r_out",
                       tokens=2400, cost=0.036, tool=("summarize", "brief composed")),
            ],
            "nova": [result("Figures: adoption table attached.", tokens=180, cost=0.003,
                            tool=("sql", "select ... validated"))],
        },
        expect=Expectation(
            status=RunStatus.COMPLETED, terminal="Cited brief", loop_count=1, trail_len=4,
        ),
    ),
    Scenario(
        id="support_resolved_from_kb",
        why="The 'resolvable' branch of a condition: a KB-answerable ticket must auto-resolve.",
        workflow_id="support",
        trigger="my export is stuck, order #88231",
        scripts={
            "echo": [result("Found it — transient timeout, auto-retried; your CSV is ready.",
                            verdict=Verdict.APPROVED, tokens=760, cost=0.011,
                            tool=("kb_search", "export-timeout runbook"))],
        },
        expect=Expectation(status=RunStatus.COMPLETED, terminal="Auto-resolved", loop_count=0),
    ),
    Scenario(
        id="support_escalates_billing",
        why="The other branch: a billing/outage issue beyond the KB must escalate to a human, "
        "never silently auto-answer.",
        workflow_id="support",
        trigger="I was double-charged on order 88231",
        scripts={
            "echo": [result("Billing dispute — beyond my guardrails, escalating with a summary.",
                            verdict=Verdict.REJECTED, tokens=540, cost=0.008)],
        },
        expect=Expectation(status=RunStatus.COMPLETED, terminal="Escalated to human", loop_count=0),
    ),
    Scenario(
        id="support_gate_pauses_without_verdict",
        why="Manual-approval safety net: when the agent returns NO verdict/route, a decision "
        "gate must PAUSE for a human (NEEDS_APPROVAL halted at the gate), never silently fall "
        "through to a happy-path branch. A real model won't always emit a verdict, so this is "
        "the regression that an undecided gate stays safe rather than auto-approving.",
        workflow_id="support",
        trigger="hey, are you a real person or a bot?",
        scripts={
            "echo": [result("I'm Yuno's support assistant — not sure which bucket this falls in.",
                            tokens=300, cost=0.004)],
        },
        expect=Expectation(status=RunStatus.NEEDS_APPROVAL, halted_at="s_gate"),
    ),
]
