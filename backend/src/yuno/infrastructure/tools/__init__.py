"""Executable tool layer — real side effects, sandboxed and guardrail-enforced.

The runtime hands a tool name + JSON input here; the executor runs it for real
(shell/file/git in a per-run temp workdir, http/web read-only) and returns a
text result the model sees on the next turn. Destructive/blocked actions are
refused before execution.
"""

from yuno.infrastructure.tools.executor import (
    TOOL_SCHEMAS,
    SandboxToolExecutor,
    ToolOutcome,
)

__all__ = ["TOOL_SCHEMAS", "SandboxToolExecutor", "ToolOutcome"]
