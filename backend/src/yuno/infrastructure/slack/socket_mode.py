"""Live Slack Socket Mode listener (no public webhook needed).

Not unit-tested — it needs real tokens and a socket to Slack. slack_sdk is
imported lazily so the rest of the app (and the test suite) never depends on it.
The inbound path it drives is the same `ChannelService` the REST `/channels/inbound`
endpoint uses, which *is* covered offline.
"""

from __future__ import annotations

from collections.abc import Callable

# on_message(channel_id, user_id, text) -> reply_text
InboundHandler = Callable[[str, str, str], str]


def build_slack_client(bot_token: str):  # type: ignore[no-untyped-def]
    from slack_sdk import WebClient

    return WebClient(token=bot_token)


def run_socket_mode(app_token: str, bot_token: str, handler: InboundHandler) -> None:
    """Block on a Slack Socket Mode connection, dispatching message events to
    `handler`. Intended to run in a daemon thread (see api/container.py)."""
    from slack_sdk import WebClient
    from slack_sdk.socket_mode import SocketModeClient
    from slack_sdk.socket_mode.request import SocketModeRequest
    from slack_sdk.socket_mode.response import SocketModeResponse

    web = WebClient(token=bot_token)
    socket = SocketModeClient(app_token=app_token, web_client=web)

    def _process(client: SocketModeClient, req: SocketModeRequest) -> None:
        client.send_socket_mode_response(SocketModeResponse(envelope_id=req.envelope_id))
        if req.type != "events_api":
            return
        event = req.payload.get("event", {})
        if event.get("type") != "message" or event.get("bot_id") or event.get("subtype"):
            return  # ignore bot echoes and edits — only real user messages
        handler(event.get("channel", ""), event.get("user", ""), event.get("text", ""))

    socket.socket_mode_request_listeners.append(_process)  # type: ignore[arg-type]
    socket.connect()
    import threading

    threading.Event().wait()  # block forever; the daemon thread is killed on exit
