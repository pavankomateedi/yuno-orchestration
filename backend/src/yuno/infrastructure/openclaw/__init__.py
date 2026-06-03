"""OpenClaw runtime adapter — implements the `Runtime` port by shelling out to the
OpenClaw CLI (`openclaw agent ... --json`), which runs exactly one agent turn.

OpenClaw is a standalone Node app, not a Python library, so the seam is the CLI,
isolated behind an injectable `CommandRunner` (clean-code: third-party behind an
adapter). Inner layers never import this; the eval harness keeps using the fake.
"""

from yuno.infrastructure.openclaw.runtime import OpenClawError, OpenClawRuntime

__all__ = ["OpenClawError", "OpenClawRuntime"]
