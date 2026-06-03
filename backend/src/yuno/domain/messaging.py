"""The async message trail between agents/channels and the live-monitoring feed.

Persisting every message is a hard requirement: the UI renders exactly this log
as the inter-agent conversation trail.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from yuno.domain.enums import Channel, EdgeTone


class Message(BaseModel):
    """One async handoff in a workflow run. `from_`/`to` are node-or-agent ids."""

    run_id: str
    seq: int  # monotonic order within a run; the trail is replayed by seq
    from_: str = Field(alias="from")
    to: str
    text: str
    tone: EdgeTone = EdgeTone.NEUTRAL
    tokens: int = 0
    cost: float = 0.0
    loop: bool = False  # True when this handoff travelled a feedback (loop) edge

    model_config = {"populate_by_name": True}


class FeedEvent(BaseModel):
    """A live-monitoring row. `kind` discriminates the payload, matching the
    design feed (msg | tool | channel | status)."""

    t: str  # HH:MM:SS, supplied by a Clock port (deterministic in tests)
    kind: str
    agent: str | None = None
    from_: str | None = Field(default=None, alias="from")
    to: str | None = None
    channel: Channel | None = None
    text: str = ""
    tone: EdgeTone = EdgeTone.NEUTRAL
    tokens: int = 0
    cost: float = 0.0

    model_config = {"populate_by_name": True}
