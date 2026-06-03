"""In-process pub/sub for the live-monitoring feed.

The workflow engine emits `FeedEvent`s to a `FeedSink`; `FeedBroadcaster` is the
sink that fans them out to subscribed WebSocket clients. Kept transport-agnostic
(it deals in queues, not sockets) so it's testable without a real connection and
could back SSE instead.
"""

from __future__ import annotations

import asyncio
from collections import deque

from yuno.domain.messaging import FeedEvent

_RECENT_CAP = 100
# Per-subscriber backlog cap. A slow/stalled client can't grow memory without
# bound; once full we drop the OLDEST event so the live view stays current rather
# than stalling the whole broadcaster.
_QUEUE_CAP = 500


class FeedBroadcaster:
    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue[FeedEvent]] = set()
        self._recent: deque[FeedEvent] = deque(maxlen=_RECENT_CAP)
        self._loop: asyncio.AbstractEventLoop | None = None

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        """Record the API event loop so `emit` (called from worker threads running
        the synchronous engine) can hand events back to it thread-safely."""
        self._loop = loop

    def emit(self, event: FeedEvent) -> None:
        """FeedSink port. Safe to call from any thread.

        When bound to the API loop (production), fan-out is marshalled onto that
        loop via `call_soon_threadsafe`, so `_fanout` only ever touches the
        subscriber set and the (non-thread-safe) asyncio queues from the loop
        thread. When unbound (tests, or pre-startup), there is no loop thread to
        race with, so a direct call is safe.
        """
        self._recent.append(event)
        if self._loop is not None and not self._loop.is_closed():
            self._loop.call_soon_threadsafe(self._fanout, event)
        else:
            self._fanout(event)

    def _fanout(self, event: FeedEvent) -> None:
        # Snapshot the set: a subscribe()/unsubscribe() on the same loop turn must
        # not mutate the set mid-iteration.
        for queue in list(self._subscribers):
            if queue.full():
                queue.get_nowait()  # drop oldest to make room (bounded backlog)
            queue.put_nowait(event)

    def subscribe(self) -> asyncio.Queue[FeedEvent]:
        queue: asyncio.Queue[FeedEvent] = asyncio.Queue(maxsize=_QUEUE_CAP)
        for event in list(self._recent)[-_QUEUE_CAP:]:  # replay so a new client isn't blank
            queue.put_nowait(event)
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[FeedEvent]) -> None:
        self._subscribers.discard(queue)

    @property
    def subscriber_count(self) -> int:
        return len(self._subscribers)
