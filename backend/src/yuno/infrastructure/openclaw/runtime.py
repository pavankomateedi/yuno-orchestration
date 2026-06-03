"""OpenClawRuntime — the `Runtime` port implemented over the OpenClaw CLI.

One `run_agent` call == one `openclaw agent` turn (OpenClaw's documented one-shot
mode), executed against a workspace materialized from the domain Agent.

NOTE — verify against your installed OpenClaw before trusting in production:
  * the `openclaw agent` flag names (`--message`, `--workspace`, `--agent`,
    `--local`, `--json`) — see `_build_command`;
  * the `--model` provider/id strings — see `_MODEL_MAP`;
  * the `--json` response field names — handled tolerantly in `envelope.py`.
All three are isolated so a mismatch is a one-line fix, never a rewrite.
"""

from __future__ import annotations

from pathlib import Path

from yuno.application.ports import AgentRequest, AgentResult
from yuno.domain.enums import ModelId
from yuno.infrastructure.openclaw.command import (
    CommandRunner,
    SubprocessCommandRunner,
)
from yuno.infrastructure.openclaw.envelope import to_agent_result
from yuno.infrastructure.openclaw.workspace import materialize_workspace

# Yuno model id -> OpenClaw `<provider>/<model-id>`. Best-effort; confirm against
# `openclaw config` for your install.
_MODEL_MAP: dict[ModelId, str] = {
    ModelId.CLAUDE_OPUS_4: "anthropic/claude-opus-4",
    ModelId.CLAUDE_SONNET_4: "anthropic/claude-sonnet-4",
    ModelId.GPT_4O: "openai/gpt-4o",
    ModelId.LLAMA_3_3_70B: "ollama/llama3.3:70b",
}

DEFAULT_TIMEOUT_SECONDS = 120.0


class OpenClawError(RuntimeError):
    """The OpenClaw CLI failed (non-zero exit, timeout, or unparseable output)."""


class OpenClawRuntime:
    def __init__(
        self,
        workspace_root: Path,
        runner: CommandRunner | None = None,
        binary: str = "openclaw",
        use_local: bool = True,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        self._workspace_root = workspace_root
        self._runner = runner or SubprocessCommandRunner()
        self._binary = binary
        self._use_local = use_local
        self._timeout = timeout

    def run_agent(self, request: AgentRequest) -> AgentResult:
        agent = request.agent
        workspace = materialize_workspace(agent, self._workspace_root)
        command = self._build_command(request, workspace)

        result = self._runner.run(command, cwd=workspace, timeout=self._timeout)
        if result.returncode != 0:
            raise OpenClawError(
                f"openclaw exited {result.returncode} for agent {agent.id!r}: "
                f"{result.stderr.strip() or result.stdout.strip()}"
            )
        return to_agent_result(result.stdout)

    def _build_command(self, request: AgentRequest, workspace: Path) -> list[str]:
        agent = request.agent
        command = [
            self._binary, "agent",
            "--agent", agent.id,
            "--workspace", str(workspace),
            "--message", request.inbox,
            "--model", _MODEL_MAP.get(agent.model, agent.model.value),
            "--json",
        ]
        if self._use_local:
            command.append("--local")  # embedded run; no gateway daemon required
        return command
