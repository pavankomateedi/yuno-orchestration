"""Shared factories and engine assembly for the test suite.

Plain `def` factories (per testing-python.mdc) build valid domain objects with
sensible defaults so each test overrides only the field it cares about.
"""

from __future__ import annotations

import pytest

from yuno.application.ports import AgentResult, ToolCall
from yuno.application.workflow_engine import WorkflowEngine
from yuno.domain.enums import Autonomy, ModelId, NodeKind, ScheduleMode
from yuno.domain.models import (
    Agent,
    Guardrails,
    Schedule,
    Workflow,
    WorkflowEdge,
    WorkflowNode,
)
from yuno.infrastructure.fakes import (
    CollectingFeedSink,
    FrozenClock,
    InMemoryAgentRepository,
    InMemoryMessageStore,
    ScriptedRuntime,
)
from yuno.infrastructure.openclaw.command import CommandResult


class FakeCommandRunner:
    """Stands in for the `openclaw` binary: returns canned stdout per agent (one
    entry consumed per call, last entry reused once exhausted) and records every
    command for assertions."""

    def __init__(self, stdout_by_agent: dict[str, list[str]], returncode: int = 0) -> None:
        self._by_agent = {k: list(v) for k, v in stdout_by_agent.items()}
        self.returncode = returncode
        self.commands: list[list[str]] = []

    @staticmethod
    def _agent_of(args: list[str]) -> str:
        return args[args.index("--agent") + 1] if "--agent" in args else "?"

    def run(self, args: list[str], cwd: object, timeout: float) -> CommandResult:
        self.commands.append(list(args))
        queue = self._by_agent.setdefault(self._agent_of(args), [""])
        stdout = queue.pop(0) if len(queue) > 1 else queue[0]
        stderr = "" if self.returncode == 0 else "openclaw failed"
        return CommandResult(self.returncode, stdout, stderr)


def make_agent(**overrides: object) -> Agent:
    base: dict[str, object] = {
        "id": "atlas",
        "name": "Atlas",
        "role": "Coder",
        "model": ModelId.CLAUDE_SONNET_4,
        "prompt": "You write tested code.",
        "tools": ["shell", "file_edit"],
        "schedule": Schedule(mode=ScheduleMode.EVENT, label="On trigger"),
        "autonomy": Autonomy.SUPERVISED,
        "guardrails": Guardrails(cost_cap=8.0, blocked=["rm -rf"]),
    }
    base.update(overrides)
    return Agent(**base)  # type: ignore[arg-type]


def make_result(output: str = "ok", **overrides: object) -> AgentResult:
    return AgentResult(output=output, **overrides)  # type: ignore[arg-type]


def tool_call(tool: str = "shell", detail: str = "echo hi", cost: float = 0.0) -> ToolCall:
    return ToolCall(tool=tool, detail=detail, cost=cost)


def linear_workflow() -> Workflow:
    """trigger -> agent(atlas) -> output. The smallest runnable graph."""
    return Workflow(
        id="lin", name="Linear", nodes=[
            WorkflowNode(id="t", kind=NodeKind.TRIGGER, label="go"),
            WorkflowNode(id="a", kind=NodeKind.AGENT, agent="atlas"),
            WorkflowNode(id="out", kind=NodeKind.OUTPUT, label="Done"),
        ], edges=[
            WorkflowEdge.link("t", "a"),
            WorkflowEdge.link("a", "out"),
        ],
    )


def make_engine(
    agents: list[Agent], scripts: dict[str, list[AgentResult]], step_budget: int = 50
) -> tuple[WorkflowEngine, InMemoryMessageStore]:
    store = InMemoryMessageStore()
    engine = WorkflowEngine(
        runtime=ScriptedRuntime(scripts),
        agents=InMemoryAgentRepository(agents),
        store=store,
        clock=FrozenClock(),
        feed=CollectingFeedSink(),
        step_budget=step_budget,
    )
    return engine, store


@pytest.fixture
def atlas() -> Agent:
    return make_agent()
