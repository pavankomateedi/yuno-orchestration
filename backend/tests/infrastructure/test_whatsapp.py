"""WhatsApp adapter: gateway send, webhook verification/signature, payload parse.
The signature check is security-critical, so it's tested directly."""

from __future__ import annotations

import hashlib
import hmac
import json

import pytest

from yuno.domain.enums import Channel
from yuno.domain.errors import GuardrailViolation
from yuno.infrastructure.whatsapp import (
    WhatsAppGateway,
    parse_inbound,
    verify_challenge,
    verify_signature,
)


class FakeSender:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    def post_text(self, to: str, text: str) -> None:
        self.sent.append((to, text))


class TestGateway:
    def test_sends_to_recipient(self) -> None:
        sender = FakeSender()
        WhatsAppGateway(sender).send(Channel.WHATSAPP, "15551234567", "hello")
        assert sender.sent == [("15551234567", "hello")]

    def test_refuses_non_whatsapp_channel(self) -> None:
        with pytest.raises(GuardrailViolation, match="cannot send to slack"):
            WhatsAppGateway(FakeSender()).send(Channel.SLACK, "x", "hi")


class TestVerifyChallenge:
    def test_accepts_matching_token(self) -> None:
        assert verify_challenge("subscribe", "s3cret", "s3cret") is True

    def test_rejects_wrong_token(self) -> None:
        assert verify_challenge("subscribe", "nope", "s3cret") is False

    def test_rejects_wrong_mode(self) -> None:
        assert verify_challenge("unsubscribe", "s3cret", "s3cret") is False


class TestVerifySignature:
    def _sign(self, body: bytes, secret: str) -> str:
        return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()

    def test_accepts_valid_signature(self) -> None:
        body = b'{"hello":"world"}'
        assert verify_signature(body, self._sign(body, "appsecret"), "appsecret") is True

    def test_rejects_tampered_body(self) -> None:
        sig = self._sign(b'{"hello":"world"}', "appsecret")
        assert verify_signature(b'{"hello":"evil"}', sig, "appsecret") is False

    def test_rejects_missing_header(self) -> None:
        assert verify_signature(b"x", None, "appsecret") is False

    def test_rejects_when_no_secret_configured(self) -> None:
        # Fail closed: without an app secret we can't trust any inbound POST.
        assert verify_signature(b"x", "sha256=abc", "") is False


class TestParseInbound:
    def _payload(self, body: str, sender: str = "15557654321") -> dict[str, object]:
        return {
            "object": "whatsapp_business_account",
            "entry": [{
                "changes": [{
                    "value": {
                        "messaging_product": "whatsapp",
                        "metadata": {"display_phone_number": "1555", "phone_number_id": "PNID1"},
                        "contacts": [{"wa_id": sender}],
                        "messages": [{
                            "from": sender, "id": "wamid.X", "timestamp": "1",
                            "type": "text", "text": {"body": body},
                        }],
                    },
                    "field": "messages",
                }],
            }],
        }

    def test_extracts_text_message(self) -> None:
        msgs = parse_inbound(self._payload("my order is stuck"))
        assert len(msgs) == 1
        assert msgs[0].sender == "15557654321"
        assert msgs[0].text == "my order is stuck"
        assert msgs[0].phone_number_id == "PNID1"

    def test_ignores_status_callbacks(self) -> None:
        # Delivery/read receipts have no messages[] — must be skipped, not crash.
        status = {"entry": [{"changes": [{"value": {"statuses": [{"status": "read"}]}}]}]}
        assert parse_inbound(status) == []

    def test_ignores_non_text_messages(self) -> None:
        payload = self._payload("x")
        payload["entry"][0]["changes"][0]["value"]["messages"][0]["type"] = "image"  # type: ignore[index]
        assert parse_inbound(payload) == []

    def test_tolerates_malformed_payload(self) -> None:
        assert parse_inbound({"entry": "garbage"}) == []
        assert parse_inbound({}) == []


def test_signature_roundtrip_with_json_dumps() -> None:
    # Mirror the route: sign the exact bytes we'll verify.
    payload = {"entry": [{"changes": []}]}
    raw = json.dumps(payload).encode()
    sig = "sha256=" + hmac.new(b"sek", raw, hashlib.sha256).hexdigest()
    assert verify_signature(raw, sig, "sek") is True
