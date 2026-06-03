"""SlackGateway send behaviour, with a fake Slack client (no network/token)."""

from __future__ import annotations

import pytest

from yuno.domain.enums import Channel
from yuno.domain.errors import GuardrailViolation
from yuno.infrastructure.slack.gateway import NullChannelGateway, SlackGateway


class FakeSlackClient:
    def __init__(self) -> None:
        self.posts: list[tuple[str, str]] = []

    def chat_postMessage(self, *, channel: str, text: str) -> object:
        self.posts.append((channel, text))
        return {"ok": True}


def test_slack_gateway_posts_to_the_recipient_channel() -> None:
    client = FakeSlackClient()
    SlackGateway(client).send(Channel.SLACK, "C123", "hello there")
    assert client.posts == [("C123", "hello there")]


def test_slack_gateway_refuses_non_slack_channel() -> None:
    with pytest.raises(GuardrailViolation, match="cannot send to whatsapp"):
        SlackGateway(FakeSlackClient()).send(Channel.WHATSAPP, "x", "hi")


def test_null_gateway_records_without_sending() -> None:
    gateway = NullChannelGateway()
    gateway.send(Channel.SLACK, "C1", "queued")
    assert gateway.sent == [(Channel.SLACK, "C1", "queued")]
