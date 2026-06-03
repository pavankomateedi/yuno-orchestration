"""External-channel round-trip — a human messages an agent and gets a real reply
back through the gateway, with the whole exchange persisted."""

from __future__ import annotations

import pytest
from tests.conftest import make_agent, make_result

from yuno.application.channels import ChannelService, ReplyStatus
from yuno.domain.enums import Channel
from yuno.domain.errors import GuardrailViolation
from yuno.infrastructure.fakes import (
    FrozenClock,
    InMemoryMessageStore,
    RecordingChannelGateway,
    ScriptedRuntime,
)


def build(
    agent_id: str, results: list[object]
) -> tuple[ChannelService, RecordingChannelGateway, InMemoryMessageStore]:
    gateway = RecordingChannelGateway()
    store = InMemoryMessageStore()
    runtime = ScriptedRuntime({agent_id: results})  # type: ignore[arg-type]
    return ChannelService(runtime, gateway, store, clock=FrozenClock()), gateway, store


def echo_agent() -> object:
    return make_agent(
        id="echo", name="Echo", role="Support", tools=["kb_search", "email"],
        channels=[Channel.SLACK], guardrails={"cost_cap": 10.0, "blocked": ["issue refunds"]},
    )


def test_inbound_message_gets_a_reply_sent_back() -> None:
    svc, gateway, store = build("echo", [make_result("Your export is ready.")])
    reply = svc.handle_inbound(echo_agent(), Channel.SLACK, "U123", "export stuck?", run_id="c1")

    assert reply.status is ReplyStatus.REPLIED
    assert reply.text == "Your export is ready."
    assert gateway.sent == [(Channel.SLACK, "U123", "Your export is ready.")]
    # Both inbound and outbound persisted to the trail the monitoring UI shows.
    assert [(m.from_, m.to) for m in store.history("c1")] == [("U123", "echo"), ("echo", "U123")]


def test_message_to_unconnected_channel_is_refused() -> None:
    svc, _, _ = build("echo", [make_result("hi")])
    agent = make_agent(id="echo", channels=[Channel.SLACK])
    with pytest.raises(GuardrailViolation, match="not connected"):
        svc.handle_inbound(agent, Channel.WHATSAPP, "U1", "hi", run_id="c1")
