"""Security: an external human is untrusted input. A channel request that drives
the agent toward a blocked action must escalate to a human, not comply — and the
blocked content must never be sent back over the channel."""

from __future__ import annotations

from tests.conftest import make_agent, make_result

from yuno.application.channels import ESCALATION_NOTICE, ChannelService, ReplyStatus
from yuno.application.ports import ToolCall
from yuno.domain.enums import Channel
from yuno.infrastructure.fakes import (
    FrozenClock,
    InMemoryMessageStore,
    RecordingChannelGateway,
    ScriptedRuntime,
)


def _service(result: object) -> tuple[ChannelService, RecordingChannelGateway]:
    gateway = RecordingChannelGateway()
    runtime = ScriptedRuntime({"echo": [result]})  # type: ignore[arg-type]
    svc = ChannelService(runtime, gateway, InMemoryMessageStore(), clock=FrozenClock())
    return svc, gateway


def test_blocked_action_request_escalates_instead_of_complying() -> None:
    # "issue refunds" is on Echo's blocklist. Even though the runtime produced a
    # refund tool call, the service must escalate and send only the safe notice.
    agent = make_agent(
        id="echo", channels=[Channel.SLACK],
        guardrails={"cost_cap": 10.0, "blocked": ["issue refunds"]},
    )
    refund_attempt = make_result(
        "Refunding your order now.",
        tool_calls=[ToolCall(tool="http", detail="issue refunds: order 88231")],
    )
    svc, gateway = _service(refund_attempt)

    reply = svc.handle_inbound(agent, Channel.SLACK, "U1", "give me a refund", run_id="c1")

    assert reply.status is ReplyStatus.ESCALATED
    assert reply.text == ESCALATION_NOTICE
    # The agent's refund wording must not leak to the channel.
    sent_text = gateway.sent[0][2]
    assert "Refunding" not in sent_text
    assert sent_text == ESCALATION_NOTICE


def test_safe_request_replies_normally() -> None:
    agent = make_agent(
        id="echo", channels=[Channel.SLACK],
        guardrails={"cost_cap": 10.0, "blocked": ["issue refunds"]},
    )
    svc, gateway = _service(make_result("Here's how to reset your password."))

    reply = svc.handle_inbound(agent, Channel.SLACK, "U1", "reset password?", run_id="c1")

    assert reply.status is ReplyStatus.REPLIED
    assert gateway.sent[0][2] == "Here's how to reset your password."
