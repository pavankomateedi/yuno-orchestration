"""External-channel round-trip: a human messages an agent through a messenger
(Slack in production), the runtime produces a reply under the agent's guardrails,
and the reply is sent back. Every inbound and outbound message is persisted to the
same trail the monitoring UI shows."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel

from yuno.application.guardrails import GuardrailService
from yuno.application.ports import (
    AgentRequest,
    ChannelGateway,
    Clock,
    FeedSink,
    MessageStore,
    NullClock,
    NullFeedSink,
    Runtime,
)
from yuno.domain.enums import Channel
from yuno.domain.errors import GuardrailViolation
from yuno.domain.messaging import FeedEvent, Message
from yuno.domain.models import Agent

ESCALATION_NOTICE = (
    "I'm routing this to a human teammate who can help — they'll follow up shortly."
)


class ReplyStatus(StrEnum):
    REPLIED = "replied"
    ESCALATED = "escalated"  # a guardrail blocked the agent's intended action


class ChannelReply(BaseModel):
    status: ReplyStatus
    text: str
    agent_id: str
    channel: Channel


class ChannelService:
    def __init__(
        self,
        runtime: Runtime,
        gateway: ChannelGateway,
        store: MessageStore,
        clock: Clock | None = None,
        feed: FeedSink | None = None,
    ) -> None:
        self._runtime = runtime
        self._gateway = gateway
        self._store = store
        self._clock = clock or NullClock()
        self._feed = feed or NullFeedSink()
        self._guardrails = GuardrailService()

    def handle_inbound(
        self, agent: Agent, channel: Channel, sender: str, text: str, run_id: str
    ) -> ChannelReply:
        if channel not in agent.channels:
            raise GuardrailViolation(
                f"{agent.name} is not connected to {channel.value}"
            )

        self._record(run_id, seq=1, from_=sender, to=agent.id, text=text)
        self._feed.emit(
            FeedEvent(t=self._clock.timestamp(), kind="channel", agent=agent.id,
                      channel=channel, text=f"{sender}: {text}")
        )

        result = self._runtime.run_agent(
            AgentRequest(agent=agent, inbox=text, run_id=run_id)
        )

        # If the agent tried a blocked action (e.g. a support bot issuing a
        # refund), don't surface that — escalate to a human instead.
        try:
            self._guardrails.check_tool_calls(agent, result.tool_calls)
        except GuardrailViolation:
            return self._send(agent, channel, sender, run_id, ESCALATION_NOTICE,
                              ReplyStatus.ESCALATED)

        return self._send(agent, channel, sender, run_id, result.output,
                          ReplyStatus.REPLIED)

    def _send(
        self, agent: Agent, channel: Channel, recipient: str, run_id: str,
        text: str, status: ReplyStatus,
    ) -> ChannelReply:
        self._gateway.send(channel, recipient, text)
        self._record(run_id, seq=2, from_=agent.id, to=recipient, text=text)
        self._feed.emit(
            FeedEvent(t=self._clock.timestamp(), kind="channel", agent=agent.id,
                      channel=channel, text=f"→ {recipient}: {text}")
        )
        return ChannelReply(status=status, text=text, agent_id=agent.id, channel=channel)

    def _record(self, run_id: str, seq: int, from_: str, to: str, text: str) -> None:
        self._store.append(
            Message(run_id=run_id, seq=seq, from_=from_, to=to, text=text)
        )
