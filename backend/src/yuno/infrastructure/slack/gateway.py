"""ChannelGateway implementations.

`SlackGateway` posts replies to Slack via an injected client (the slack_sdk
WebClient satisfies the `SlackClient` Protocol, but tests inject a fake — no
network, no token needed for the suite). `NullChannelGateway` is used when Slack
isn't configured, so the channel round-trip still works locally (reply is returned
by the API and persisted) without sending anywhere.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from yuno.domain.enums import Channel
from yuno.domain.errors import GuardrailViolation


@runtime_checkable
class SlackClient(Protocol):
    def chat_postMessage(self, *, channel: str, text: str) -> object: ...


class SlackGateway:
    def __init__(self, client: SlackClient) -> None:
        self._client = client

    def send(self, channel: Channel, recipient: str, text: str) -> None:
        if channel is not Channel.SLACK:
            raise GuardrailViolation(f"SlackGateway cannot send to {channel.value}")
        self._client.chat_postMessage(channel=recipient, text=text)


class NullChannelGateway:
    """No-op sink for when no real channel is configured. Records sends so the
    local demo can still surface what *would* have been delivered."""

    def __init__(self) -> None:
        self.sent: list[tuple[Channel, str, str]] = []

    def send(self, channel: Channel, recipient: str, text: str) -> None:
        self.sent.append((channel, recipient, text))
