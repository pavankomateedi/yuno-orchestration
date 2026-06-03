"""A ChannelGateway that routes each send to the per-channel gateway.

Lets Slack and WhatsApp (and future channels) be enabled independently: a reply
on `whatsapp` goes to the WhatsApp gateway, `slack` to Slack, and anything with
no configured gateway falls back to the Null sink (recorded, not sent) so the
round-trip still completes locally.
"""

from __future__ import annotations

from yuno.application.ports import ChannelGateway
from yuno.domain.enums import Channel
from yuno.infrastructure.slack import NullChannelGateway


class CompositeChannelGateway:
    def __init__(self, by_channel: dict[Channel, ChannelGateway]) -> None:
        self._by_channel = by_channel
        self._fallback = NullChannelGateway()

    def send(self, channel: Channel, recipient: str, text: str) -> None:
        self._by_channel.get(channel, self._fallback).send(channel, recipient, text)
