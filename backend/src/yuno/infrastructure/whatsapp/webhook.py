"""WhatsApp webhook helpers — pure functions, no framework or I/O.

Meta's webhook has two halves:
  * GET  verification handshake (hub.mode/hub.verify_token/hub.challenge).
  * POST message delivery, signed with X-Hub-Signature-256 = HMAC-SHA256(app
    secret, raw body). We verify the signature against the *raw* bytes before
    trusting anything — an unsigned/forged POST must never drive an agent.

Kept side-effect-free so the security logic is unit-tested directly.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass


def verify_challenge(mode: str | None, token: str | None, expected_token: str) -> bool:
    """True when Meta's subscribe handshake presents the configured verify token.

    Fail closed if no verify token is configured: an unconfigured webhook must
    never complete the ownership handshake (don't rely on the compare alone).
    """
    if not expected_token:
        return False
    return mode == "subscribe" and bool(token) and hmac.compare_digest(
        token or "", expected_token
    )


def verify_signature(raw_body: bytes, header: str | None, app_secret: str) -> bool:
    """Validate X-Hub-Signature-256 against the raw request body.

    Header form is ``sha256=<hexdigest>``. Uses a constant-time compare. Missing
    header or missing secret → not verified (fail closed).
    """
    if not header or not app_secret or not header.startswith("sha256="):
        return False
    expected = hmac.new(app_secret.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(header.removeprefix("sha256="), expected)


@dataclass(frozen=True)
class InboundText:
    """One inbound WhatsApp text message, flattened from Meta's nested payload."""

    sender: str         # the customer's phone number (wa_id), used as the reply `to`
    text: str
    phone_number_id: str  # the business number that received it


def parse_inbound(payload: dict[str, object]) -> list[InboundText]:
    """Extract text messages from a Cloud API webhook payload.

    Tolerant by design: status callbacks (delivered/read), non-text message
    types, and malformed entries are skipped rather than raising — Meta sends
    many non-message events to the same webhook.
    Path: entry[].changes[].value.messages[] with value.metadata.phone_number_id.
    """
    out: list[InboundText] = []
    for entry in _as_list(payload.get("entry")):
        for change in _as_list(_get(entry, "changes")):
            value = _get(change, "value")
            if not isinstance(value, dict):
                continue
            metadata = value.get("metadata")
            phone_number_id = (
                metadata.get("phone_number_id", "") if isinstance(metadata, dict) else ""
            )
            for message in _as_list(value.get("messages")):
                if not isinstance(message, dict) or message.get("type") != "text":
                    continue
                text_obj = message.get("text")
                body = text_obj.get("body", "") if isinstance(text_obj, dict) else ""
                sender = message.get("from", "")
                if isinstance(sender, str) and isinstance(body, str) and sender and body:
                    out.append(
                        InboundText(sender=sender, text=body, phone_number_id=str(phone_number_id))
                    )
    return out


def parse_inbound_bytes(raw_body: bytes) -> list[InboundText]:
    try:
        payload = json.loads(raw_body)
    except json.JSONDecodeError:
        return []
    return parse_inbound(payload) if isinstance(payload, dict) else []


def _as_list(value: object) -> list[object]:
    return value if isinstance(value, list) else []


def _get(obj: object, key: str) -> object:
    return obj.get(key) if isinstance(obj, dict) else None
