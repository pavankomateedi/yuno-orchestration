"""FeedBroadcaster pub/sub, driven without real sockets."""

from __future__ import annotations

import asyncio

from yuno.domain.messaging import FeedEvent
from yuno.infrastructure.realtime import FeedBroadcaster


def _event(text: str) -> FeedEvent:
    return FeedEvent(t="12:00:00", kind="status", text=text)


def test_emit_fans_out_to_each_subscriber() -> None:
    async def scenario() -> tuple[str, str]:
        broadcaster = FeedBroadcaster()
        a, b = broadcaster.subscribe(), broadcaster.subscribe()
        broadcaster.emit(_event("hello"))
        return (await a.get()).text, (await b.get()).text

    assert asyncio.run(scenario()) == ("hello", "hello")


def test_new_subscriber_gets_recent_replay() -> None:
    async def scenario() -> str:
        broadcaster = FeedBroadcaster()
        broadcaster.emit(_event("earlier"))  # before anyone subscribes
        queue = broadcaster.subscribe()
        return (await queue.get()).text

    assert asyncio.run(scenario()) == "earlier"


def test_unsubscribe_stops_delivery() -> None:
    broadcaster = FeedBroadcaster()
    queue = broadcaster.subscribe()
    assert broadcaster.subscriber_count == 1
    broadcaster.unsubscribe(queue)
    assert broadcaster.subscriber_count == 0


def test_slow_subscriber_queue_is_bounded_and_drops_oldest() -> None:
    # A stalled client (never drains its queue) must not grow memory without bound.
    # Once full, the oldest event is dropped so the broadcaster stays live.
    async def scenario() -> tuple[int, str]:
        from yuno.infrastructure import realtime

        broadcaster = FeedBroadcaster()
        queue = broadcaster.subscribe()
        total = realtime._QUEUE_CAP + 50
        for i in range(total):
            broadcaster.emit(_event(f"e{i}"))
        # Never larger than the cap, and the oldest were dropped (newest retained).
        first = await queue.get()
        return queue.qsize() + 1, first.text

    size, first_text = asyncio.run(scenario())
    from yuno.infrastructure import realtime

    assert size <= realtime._QUEUE_CAP
    assert first_text != "e0"  # the earliest events were dropped to make room
