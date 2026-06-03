// Subscribes to the backend's live WebSocket feed at /api/ws/feed. `live` toggles
// the connection; events accumulate newest-first, capped, matching the design's
// monitoring view.
import { useEffect, useRef, useState } from "react";
import { API_ORIGIN } from "./api";
import type { FeedEvent } from "./types";

// Each event carries a client-assigned monotonic `seq` so the prepend-heavy feed
// can use a stable React key (index keys would re-bind every row on each prepend).
export type KeyedFeedEvent = FeedEvent & { seq: number };

const CAP = 60;

function feedUrl(): string {
  // Same-origin in prod (API_ORIGIN === ""): derive ws(s) from the page origin so
  // it works behind CloudFront/ALB without hardcoding a host.
  const base = API_ORIGIN || window.location.origin;
  return base.replace(/^http/, "ws") + "/api/ws/feed";
}

export function useFeed(live: boolean): KeyedFeedEvent[] {
  const [events, setEvents] = useState<KeyedFeedEvent[]>([]);
  const socketRef = useRef<WebSocket | null>(null);
  const seqRef = useRef(0);

  useEffect(() => {
    if (!live) {
      socketRef.current?.close();
      socketRef.current = null;
      return;
    }
    const socket = new WebSocket(feedUrl());
    socketRef.current = socket;
    socket.onmessage = (e) => {
      // Ignore late messages from a socket that's already being torn down.
      if (socketRef.current !== socket) return;
      const event = JSON.parse(e.data) as FeedEvent;
      setEvents((prev) => [{ ...event, seq: seqRef.current++ }, ...prev].slice(0, CAP));
    };
    return () => {
      socketRef.current = null;
      socket.close();
    };
  }, [live]);

  return events;
}
