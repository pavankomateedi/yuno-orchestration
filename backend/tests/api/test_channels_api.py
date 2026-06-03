"""External-channel HTTP round trip (Slack disabled → NullChannelGateway) plus
the WhatsApp webhook verification + signed-inbound path."""

from __future__ import annotations

import hashlib
import hmac
import json
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from yuno.api.app import create_app
from yuno.api.container import build_container
from yuno.api.settings import Settings

WA_VERIFY = "verify-me"
WA_SECRET = "app-secret"


@pytest.fixture
def client() -> Iterator[TestClient]:
    container = build_container(Settings(db_path=":memory:", runtime="demo", seed=True))
    with TestClient(create_app(container)) as test_client:
        yield test_client


@pytest.fixture
def wa_client() -> Iterator[TestClient]:
    # Webhook RECEIPT only needs the verify token + app secret. We deliberately
    # omit the send creds (phone_number_id/access_token) so the agent's reply
    # routes through the Null gateway instead of the real Graph API — proving the
    # two halves are independently gated and keeping the test offline.
    container = build_container(Settings(
        db_path=":memory:", runtime="demo", seed=True,
        wa_verify_token=WA_VERIFY, wa_app_secret=WA_SECRET,
    ))
    with TestClient(create_app(container)) as test_client:
        yield test_client


def test_channel_bindings_report_connected_agents(client: TestClient) -> None:
    bindings = client.get("/api/channels").json()
    assert bindings["slack"] == "echo"      # Echo is the Slack-connected concierge
    assert bindings["telegram"] == "iris"


def test_inbound_message_gets_an_agent_reply(client: TestClient) -> None:
    resp = client.post(
        "/api/channels/inbound",
        json={"channel": "slack", "sender": "C123", "text": "my export is stuck"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "replied"
    assert body["agent_id"] == "echo"
    assert body["text"]


def test_whatsapp_bindings_include_echo(client: TestClient) -> None:
    assert client.get("/api/channels").json()["whatsapp"] == "echo"


def test_whatsapp_verify_echoes_challenge_with_right_token(wa_client: TestClient) -> None:
    resp = wa_client.get(
        "/api/channels/whatsapp",
        params={"hub.mode": "subscribe", "hub.verify_token": WA_VERIFY, "hub.challenge": "42"},
    )
    assert resp.status_code == 200
    assert resp.text == "42"


def test_whatsapp_verify_rejects_wrong_token(wa_client: TestClient) -> None:
    resp = wa_client.get(
        "/api/channels/whatsapp",
        params={"hub.mode": "subscribe", "hub.verify_token": "wrong", "hub.challenge": "42"},
    )
    assert resp.status_code == 403


def _wa_payload(text: str, sender: str = "15557654321") -> bytes:
    return json.dumps({
        "object": "whatsapp_business_account",
        "entry": [{"changes": [{"value": {
            "metadata": {"phone_number_id": "PNID"},
            "messages": [{"from": sender, "type": "text", "text": {"body": text}}],
        }, "field": "messages"}]}],
    }).encode()


def test_whatsapp_inbound_rejects_bad_signature(wa_client: TestClient) -> None:
    raw = _wa_payload("hi")
    resp = wa_client.post(
        "/api/channels/whatsapp", content=raw,
        headers={"X-Hub-Signature-256": "sha256=deadbeef", "Content-Type": "application/json"},
    )
    assert resp.status_code == 403


def _signed(raw: bytes) -> dict[str, str]:
    sig = "sha256=" + hmac.new(WA_SECRET.encode(), raw, hashlib.sha256).hexdigest()
    return {"X-Hub-Signature-256": sig, "Content-Type": "application/json"}


def test_whatsapp_inbound_processes_signed_message(wa_client: TestClient) -> None:
    raw = _wa_payload("my order is stuck")
    resp = wa_client.post("/api/channels/whatsapp", content=raw, headers=_signed(raw))
    assert resp.status_code == 200
    assert resp.json() == {"handled": 1, "failed": 0}


def test_whatsapp_inbound_returns_200_even_when_handling_raises(
    monkeypatch: pytest.MonkeyPatch, wa_client: TestClient
) -> None:
    # A per-message handler error must NOT become a 500 — that would make Meta
    # retry the batch for days, duplicating agent runs/cost/replies.
    from yuno.application.channels import ChannelService

    def boom(*_a: object, **_k: object) -> object:
        raise RuntimeError("model exploded")

    monkeypatch.setattr(ChannelService, "handle_inbound", boom)
    raw = _wa_payload("trigger the error")
    resp = wa_client.post("/api/channels/whatsapp", content=raw, headers=_signed(raw))
    assert resp.status_code == 200
    assert resp.json() == {"handled": 0, "failed": 1}


def test_whatsapp_verify_fails_closed_when_token_unconfigured(client: TestClient) -> None:
    # `client` has no wa_verify_token set; the handshake must never succeed.
    resp = client.get(
        "/api/channels/whatsapp",
        params={"hub.mode": "subscribe", "hub.verify_token": "", "hub.challenge": "x"},
    )
    assert resp.status_code == 403
