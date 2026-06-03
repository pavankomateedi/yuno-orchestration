"""Application layer — use cases and the ports (interfaces) they depend on.

Depends only on the domain and on these ports. Concrete adapters (SQLite,
OpenClaw, Slack, Anthropic) live in `yuno.infrastructure` and are injected in.
"""
