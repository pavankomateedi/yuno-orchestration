"""External-channel endpoints.

`POST /channels/inbound` is the HTTP entry into the same `ChannelService` the live
Slack Socket Mode listener drives — so the human-chats-an-agent round trip is
demoable (and tested) without Slack credentials, and identical with them.
"""

from __future__ import annotations

import logging
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from yuno.api.container import Container
from yuno.api.deps import get_container
from yuno.application.channels import ChannelReply
from yuno.domain.enums import Channel
from yuno.infrastructure.whatsapp import (
    parse_inbound,
    verify_challenge,
    verify_signature,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/channels", tags=["channels"])


class InboundMessage(BaseModel):
    channel: Channel = Channel.SLACK
    sender: str
    text: str


@router.get("")
def channel_bindings(container: Container = Depends(get_container)) -> dict[str, str | None]:
    """Which agent answers on each channel — powers the UI's connection badges."""
    return {ch.value: container.agent_for_channel(ch) for ch in Channel}


@router.post("/inbound")
async def inbound(
    body: InboundMessage, container: Container = Depends(get_container)
) -> ChannelReply:
    agent_id = container.agent_for_channel(body.channel)
    if agent_id is None:
        raise HTTPException(404, f"no agent connected to {body.channel.value}")
    agent = container.agents.get(agent_id)
    return await run_in_threadpool(
        container.channel_service.handle_inbound,
        agent, body.channel, body.sender, body.text, uuid4().hex,
    )


# ── WhatsApp Cloud API webhook ───────────────────────────────────────────────
# Meta needs a public endpoint: a GET handshake to verify ownership, then signed
# POSTs delivering messages. (Slack uses outbound Socket Mode and needs neither.)


@router.get("/whatsapp")
def whatsapp_verify(
    request: Request, container: Container = Depends(get_container)
) -> Response:
    """Meta's subscription handshake: echo hub.challenge iff the verify token matches."""
    params = request.query_params
    if verify_challenge(
        params.get("hub.mode"),
        params.get("hub.verify_token"),
        container.settings.wa_verify_token,
    ):
        return Response(content=params.get("hub.challenge", ""), media_type="text/plain")
    raise HTTPException(403, "verification failed")


@router.post("/whatsapp")
async def whatsapp_inbound(
    request: Request, container: Container = Depends(get_container)
) -> dict[str, int]:
    """Signed inbound delivery. We verify X-Hub-Signature-256 over the RAW body
    before trusting it, then route each text message through the same
    ChannelService the REST/Slack paths use. Always 200 so Meta doesn't retry."""
    raw = await request.body()
    if not verify_signature(
        raw, request.headers.get("X-Hub-Signature-256"), container.settings.wa_app_secret
    ):
        raise HTTPException(403, "bad signature")

    import json

    try:
        payload = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        return {"handled": 0, "failed": 0}  # ack malformed body; never retry-loop
    messages = parse_inbound(payload) if isinstance(payload, dict) else []

    agent_id = container.agent_for_channel(Channel.WHATSAPP)
    if agent_id is None:
        return {"handled": 0, "failed": 0}  # acknowledge; nothing bound to WhatsApp
    agent = container.agents.get(agent_id)

    # Handle each message independently and ALWAYS return 200. A per-message error
    # (model/transport/guardrail) must not surface as a 500 — Meta retries non-2xx
    # for days, which would re-run every message and duplicate cost + replies.
    handled = failed = 0
    for msg in messages:
        try:
            await run_in_threadpool(
                container.channel_service.handle_inbound,
                agent, Channel.WHATSAPP, msg.sender, msg.text, uuid4().hex,
            )
            handled += 1
        except Exception:
            logger.exception("whatsapp message handling failed for %s", msg.sender)
            failed += 1
    return {"handled": handled, "failed": failed}
