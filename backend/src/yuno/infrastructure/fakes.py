"""Deterministic, in-memory adapters for the ports. These make the whole harness
offline and seeded: no network, no clock, no randomness — the same inputs always
produce the same run. Production swaps these for SQLite/OpenClaw/Slack behind the
identical port interfaces."""

from __future__ import annotations

from collections import defaultdict

from yuno.application.ports import AgentRequest, AgentResult
from yuno.application.runs import RunSummary
from yuno.application.workflow_engine import RunResult
from yuno.domain.enums import Channel
from yuno.domain.errors import NotFoundError
from yuno.domain.messaging import FeedEvent, Message
from yuno.domain.models import Agent, Workflow


class InMemoryAgentRepository:
    def __init__(self, agents: list[Agent] | None = None) -> None:
        self._agents: dict[str, Agent] = {a.id: a for a in (agents or [])}

    def add(self, agent: Agent) -> Agent:
        self._agents[agent.id] = agent
        return agent

    def get(self, agent_id: str) -> Agent:
        try:
            return self._agents[agent_id]
        except KeyError:
            raise NotFoundError(f"no agent {agent_id!r}") from None

    def list(self) -> list[Agent]:
        return list(self._agents.values())

    def update(self, agent: Agent) -> Agent:
        if agent.id not in self._agents:
            raise NotFoundError(f"no agent {agent.id!r}")
        self._agents[agent.id] = agent
        return agent

    def delete(self, agent_id: str) -> None:
        if self._agents.pop(agent_id, None) is None:
            raise NotFoundError(f"no agent {agent_id!r}")


class InMemoryWorkflowRepository:
    def __init__(self, workflows: list[Workflow] | None = None) -> None:
        self._workflows: dict[str, Workflow] = {w.id: w for w in (workflows or [])}

    def add(self, workflow: Workflow) -> Workflow:
        self._workflows[workflow.id] = workflow
        return workflow

    def get(self, workflow_id: str) -> Workflow:
        try:
            return self._workflows[workflow_id]
        except KeyError:
            raise NotFoundError(f"no workflow {workflow_id!r}") from None

    def list(self) -> list[Workflow]:
        return list(self._workflows.values())


class InMemoryMessageStore:
    def __init__(self) -> None:
        self._by_run: dict[str, list[Message]] = defaultdict(list)

    def append(self, message: Message) -> None:
        self._by_run[message.run_id].append(message)

    def history(self, run_id: str) -> list[Message]:
        return sorted(self._by_run[run_id], key=lambda m: m.seq)


class CollectingFeedSink:
    def __init__(self) -> None:
        self.events: list[FeedEvent] = []

    def emit(self, event: FeedEvent) -> None:
        self.events.append(event)


class RecordingChannelGateway:
    """Records outbound channel sends instead of hitting Slack."""

    def __init__(self) -> None:
        self.sent: list[tuple[Channel, str, str]] = []

    def send(self, channel: Channel, recipient: str, text: str) -> None:
        self.sent.append((channel, recipient, text))


class InMemoryRunStore:
    """In-memory RunStore for tests: records the RUNNING placeholder and the
    final saved RunSummary, queryable by run_id."""

    def __init__(self) -> None:
        self._runs: dict[str, RunSummary] = {}

    def mark_running(self, run_id: str, workflow_id: str, started_at: str) -> None:
        self._runs[run_id] = RunSummary(
            run_id=run_id, workflow_id=workflow_id, status="running",
            started_at=started_at,
        )

    def save(self, run: RunResult, started_at: str) -> None:
        self._runs[run.run_id] = RunSummary(
            run_id=run.run_id, workflow_id=run.workflow_id, status=run.status.value,
            terminal=run.terminal, loop_count=run.loop_count, steps=run.steps,
            total_tokens=run.total_tokens, total_cost=run.total_cost,
            error=run.error, started_at=started_at,
        )

    def get(self, run_id: str) -> RunSummary | None:
        return self._runs.get(run_id)

    def list(self) -> list[RunSummary]:
        return list(self._runs.values())


class FrozenClock:
    def __init__(self, fixed: str = "12:00:00") -> None:
        self._fixed = fixed

    def timestamp(self) -> str:
        return self._fixed


class ScriptedRuntime:
    """A fake Runtime that replays a fixed script of results per agent.

    Each agent maps to a list of `AgentResult`s consumed in order across the run
    (so a reviewer can REJECT on its first turn and APPROVE on its second — that's
    what makes the feedback loop terminate deterministically). Running an agent
    more times than it was scripted is a loud error, not a silent repeat — an
    unbounded loop should surface, not be masked."""

    def __init__(self, scripts: dict[str, list[AgentResult]]) -> None:
        self._scripts = {aid: list(results) for aid, results in scripts.items()}
        self._cursor: dict[str, int] = defaultdict(int)
        self.calls: list[str] = []

    def run_agent(self, request: AgentRequest) -> AgentResult:
        agent_id = request.agent.id
        self.calls.append(agent_id)
        results = self._scripts.get(agent_id)
        if not results:
            raise KeyError(f"no script for agent {agent_id!r}")
        index = self._cursor[agent_id]
        if index >= len(results):
            raise IndexError(
                f"agent {agent_id!r} was run {index + 1} times but only "
                f"{len(results)} result(s) were scripted"
            )
        self._cursor[agent_id] = index + 1
        return results[index]
