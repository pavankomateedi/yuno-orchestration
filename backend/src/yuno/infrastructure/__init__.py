"""Infrastructure layer — adapters that implement the application ports.

`fakes` holds deterministic, offline implementations used by the eval harness and
tests. Production adapters (SQLite store, OpenClaw runtime, Slack gateway) land
here too, behind the same ports, without touching inner layers.
"""
