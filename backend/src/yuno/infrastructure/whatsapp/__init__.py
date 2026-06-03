"""WhatsApp channel adapter — implements the ChannelGateway port over the Meta
WhatsApp Cloud API, plus the inbound webhook (verification + signature check +
payload parsing).

Unlike Slack's Socket Mode (outbound-only), WhatsApp requires a public inbound
webhook. The app already has a public HTTPS surface (CloudFront -> ALB), so the
webhook lives at /api/channels/whatsapp with no extra tunnel.
"""

from yuno.infrastructure.whatsapp.gateway import (
    HttpSender,
    WhatsAppGateway,
)
from yuno.infrastructure.whatsapp.webhook import (
    InboundText,
    parse_inbound,
    verify_challenge,
    verify_signature,
)

__all__ = [
    "HttpSender",
    "InboundText",
    "WhatsAppGateway",
    "parse_inbound",
    "verify_challenge",
    "verify_signature",
]
