"""Ports — the interfaces the application depends on, implemented by outer
layers (the Dependency Rule: code points inward). The eval harness implements
every port with a deterministic fake so it runs offline and seeded."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from pydantic import BaseModel, Field

from yuno.domain.enums import Channel, Verdict
from yuno.domain.messaging import FeedEvent, Message
from yuno.domain.models import Agent, Workflow


class ToolCall(BaseModel):
    """A single side-effecting tool invocation an agent made during a turn."""

    tool: str
    detail: str = ""
    tokens: int = 0
    cost: float = 0.0


class AgentRequest(BaseModel):
    """What the orchestrator hands the runtime to run one agent turn."""

    agent: Agent
    inbox: str  # the message text delivered to this agent
    run_id: str


class AgentResult(BaseModel):
    """What the runtime returns after executing one agent turn.

    `verdict` is set by reviewing agents and read by a downstream condition node.
    `route` lets an agent with several out-edges name which one to follow (keeps
    routing data-driven rather than hardcoded). `needs_approval` pauses the run
    when a privileged capability requires human sign-off.
    """

    output: str
    verdict: Verdict | None = None
    route: str | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)
    tokens: int = 0
    cost: float = 0.0
    needs_approval: bool = False


@runtime_checkable
class Runtime(Protocol):
    """The agent execution engine (OpenClaw in production). The orchestrator owns
    no agent logic; the runtime owns no persistence."""

    def run_agent(self, request: AgentRequest) -> AgentResult: ...


@runtime_checkable
class AgentRepository(Protocol):
    def add(self, agent: Agent) -> Agent: ...
    def get(self, agent_id: str) -> Agent: ...      # raises NotFoundError
    def list(self) -> list[Agent]: ...
    def update(self, agent: Agent) -> Agent: ...    # raises NotFoundError
    def delete(self, agent_id: str) -> None: ...    # raises NotFoundError


@runtime_checkable
class WorkflowRepository(Protocol):
    def add(self, workflow: Workflow) -> Workflow: ...
    def get(self, workflow_id: str) -> Workflow: ...
    def list(self) -> list[Workflow]: ...


@runtime_checkable
class MessageStore(Protocol):
    """Persists the full inter-agent + channel message trail. The monitoring UI
    renders exactly this log."""

    def append(self, message: Message) -> None: ...
    def history(self, run_id: str) -> list[Message]: ...


@runtime_checkable
class FeedSink(Protocol):
    """Receives live-monitoring events (WebSocket push in production)."""

    def emit(self, event: FeedEvent) -> None: ...


@runtime_checkable
class ChannelGateway(Protocol):
    """Webhook in/out for an external messenger (Slack in production)."""

    def send(self, channel: Channel, recipient: str, text: str) -> None: ...


@runtime_checkable
class Clock(Protocol):
    def timestamp(self) -> str: ...  # HH:MM:SS for feed rows


class NullClock:
    """Default Clock for services run without a real one (e.g. unit tests)."""

    def timestamp(self) -> str:
        return "00:00:00"


class NullFeedSink:
    """Default FeedSink that drops events — for runs with no live monitor attached."""

    def emit(self, event: FeedEvent) -> None:
        return None
