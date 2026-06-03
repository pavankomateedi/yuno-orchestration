"""WhatsApp ChannelGateway — sends a reply via the Meta Cloud API.

The actual HTTPS POST is behind an injectable `HttpSender` Protocol, so the
gateway is unit-tested with a fake (no network, no token) exactly like the Slack
adapter. `HttpxSender` is the production implementation.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from yuno.domain.enums import Channel
from yuno.domain.errors import GuardrailViolation

# Meta Graph API version pinned so a server-side bump can't silently change behaviour.
GRAPH_VERSION = "v21.0"


@runtime_checkable
class HttpSender(Protocol):
    """Posts a WhatsApp text message. Returns nothing; raises on transport error."""

    def post_text(self, to: str, text: str) -> None: ...


class WhatsAppGateway:
    def __init__(self, sender: HttpSender) -> None:
        self._sender = sender

    def send(self, channel: Channel, recipient: str, text: str) -> None:
        if channel is not Channel.WHATSAPP:
            raise GuardrailViolation(f"WhatsAppGateway cannot send to {channel.value}")
        self._sender.post_text(recipient, text)


class HttpxSender:
    """Production sender: POST https://graph.facebook.com/<ver>/<phone_number_id>/messages."""

    def __init__(self, phone_number_id: str, access_token: str) -> None:
        self._url = (
            f"https://graph.facebook.com/{GRAPH_VERSION}/{phone_number_id}/messages"
        )
        self._token = access_token

    def post_text(self, to: str, text: str) -> None:
        import httpx

        response = httpx.post(
            self._url,
            headers={"Authorization": f"Bearer {self._token}"},
            json={
                "messaging_product": "whatsapp",
                "recipient_type": "individual",
                "to": to,
                "type": "text",
                "text": {"body": text},
            },
            timeout=15.0,
        )
        response.raise_for_status()
