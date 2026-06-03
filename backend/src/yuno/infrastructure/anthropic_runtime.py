"""AnthropicRuntime — a REAL agent runtime: Claude API + a tool-execution loop.

This is the production answer to the PRD's "the runtime must actually execute
agent logic — not a UI mockup." One `run_agent` call drives a real multi-turn
Claude tool-use loop:

    build system prompt (persona + memory + control-envelope instruction)
    -> model turn -> if it requests tools, run them in the sandbox, feed results
    -> repeat until the model stops -> parse the final reply for verdict/route.

Chosen over OpenClaw because the `openclaw` npm package is an empty placeholder
and the real distribution is an always-on daemon unsuited to a stateless
container (see README). It sits behind the same `Runtime` port, so the engine,
guardrails, channels, and the whole eval harness are unchanged.

The Anthropic SDK call is behind a `ModelClient` Protocol so tests drive the
full loop with a deterministic fake — no network, no key, no spend.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Protocol, cast, runtime_checkable

from yuno.application.ports import AgentRequest, AgentResult, ToolCall
from yuno.domain.enums import ModelId
from yuno.domain.models import Agent
from yuno.infrastructure.openclaw.envelope import parse_control_envelope
from yuno.infrastructure.tools.executor import (
    TOOL_SCHEMAS,
    SandboxToolExecutor,
    cleanup_workdir,
    make_workdir,
)

logger = logging.getLogger(__name__)

# Yuno model id -> current Anthropic model string. Non-Claude ids fall back to a
# capable Claude model (the platform standardises on Claude for execution).
_MODEL_MAP: dict[ModelId, str] = {
    ModelId.CLAUDE_OPUS_4: "claude-opus-4-7",
    ModelId.CLAUDE_SONNET_4: "claude-sonnet-4-6",
    ModelId.GPT_4O: "claude-sonnet-4-6",
    ModelId.LLAMA_3_3_70B: "claude-haiku-4-5",
}
# $ per 1M tokens (input, output) for cost accounting.
_PRICES: dict[str, tuple[float, float]] = {
    "claude-opus-4-7": (5.0, 25.0),
    "claude-sonnet-4-6": (3.0, 15.0),
    "claude-haiku-4-5": (1.0, 5.0),
}
_MAX_TURNS = 6        # safety cap on tool-loop iterations per agent turn
_MAX_TOKENS = 4096


@runtime_checkable
class ModelClient(Protocol):
    """The slice of the Anthropic SDK the runtime needs. `create` returns an
    object with `.content` (blocks), `.stop_reason`, and `.usage`."""

    def create(
        self, *, model: str, max_tokens: int, system: str,
        messages: list[dict[str, Any]], tools: list[dict[str, Any]],
    ) -> Any: ...


class AnthropicModelClient:
    """Production ModelClient over the real Anthropic SDK."""

    def __init__(self, api_key: str | None = None) -> None:
        import anthropic

        self._client = anthropic.Anthropic(api_key=api_key) if api_key else anthropic.Anthropic()

    def create(
        self, *, model: str, max_tokens: int, system: str,
        messages: list[dict[str, Any]], tools: list[dict[str, Any]],
    ) -> Any:
        # Our plain dicts match the SDK's TypedDict params at runtime; the SDK's
        # strict param unions don't accept dict[str, Any] statically, so cast at
        # this one boundary rather than mirror its full type surface.
        return self._client.messages.create(
            model=model, max_tokens=max_tokens, system=system,
            messages=cast(Any, messages), tools=cast(Any, tools),
        )


def build_system_prompt(agent: Agent) -> str:
    """Persona + memory + the control-envelope contract, as the system prompt."""
    memory = "\n".join(f"- {m}" for m in agent.memory) or "- (none yet)"
    return (
        f"You are {agent.name}, {agent.role}.\n\n{agent.prompt}\n\n"
        f"## Persistent memory\n{memory}\n\n"
        "## Routing decision\n"
        "If your role is to judge, review, triage, approve, or otherwise decide an "
        "outcome, you MUST end your final message with a fenced decision block "
        "exactly like:\n"
        "```yuno\n"
        '{\"verdict\": \"approved\" | \"rejected\", \"route\": null, '
        '\"needs_approval\": false}\n'
        "```\n"
        "Use \"approved\" for the success/resolved/proceed path and \"rejected\" for "
        "the failure/escalate/send-back path. Only omit the block if your turn is "
        "purely informational with no downstream decision."
    )


class AnthropicRuntime:
    def __init__(
        self,
        client: ModelClient | None = None,
        workspace_root: Path | None = None,
        api_key: str | None = None,
        max_turns: int = _MAX_TURNS,
    ) -> None:
        self._client = client or AnthropicModelClient(api_key)
        self._root = workspace_root or Path(".tool-workdirs")
        self._max_turns = max_turns

    def run_agent(self, request: AgentRequest) -> AgentResult:
        agent = request.agent
        model = _MODEL_MAP.get(agent.model, "claude-sonnet-4-6")
        tools = [
            {"name": t, **TOOL_SCHEMAS[t]} for t in agent.tools if t in TOOL_SCHEMAS
        ]
        # Don't silently drop a granted-but-not-executable tool — log it so the
        # gap between what an agent is granted and what the runtime can run is
        # visible (see DECLARED_ONLY_TOOLS).
        unrunnable = [t for t in agent.tools if t not in TOOL_SCHEMAS]
        if unrunnable:
            logger.warning(
                "agent %s granted non-executable tool(s) %s — not offered to the model",
                agent.id, unrunnable,
            )
        workdir = make_workdir(self._root, request.run_id, agent.id)
        executor = SandboxToolExecutor(agent=agent, workdir=workdir)

        messages: list[dict[str, Any]] = [{"role": "user", "content": request.inbox}]
        in_tokens = out_tokens = 0
        final_text = ""

        try:
            for _ in range(self._max_turns):
                resp = self._client.create(
                    model=model, max_tokens=_MAX_TOKENS,
                    system=build_system_prompt(agent), messages=messages, tools=tools,
                )
                in_tokens += getattr(resp.usage, "input_tokens", 0)
                out_tokens += getattr(resp.usage, "output_tokens", 0)

                tool_uses = [b for b in resp.content if getattr(b, "type", None) == "tool_use"]
                final_text = "".join(
                    b.text for b in resp.content if getattr(b, "type", None) == "text"
                )
                if resp.stop_reason != "tool_use" or not tool_uses:
                    break

                messages.append({"role": "assistant", "content": resp.content})
                results = []
                for tu in tool_uses:
                    outcome = executor.run(tu.name, _coerce_input(tu.input))
                    results.append({
                        "type": "tool_result", "tool_use_id": tu.id,
                        "content": outcome.result,
                    })
                messages.append({"role": "user", "content": results})
        finally:
            cleanup_workdir(self._root, request.run_id)

        envelope = parse_control_envelope(final_text)
        tool_calls = [
            ToolCall(tool=o.tool, detail=o.detail, tokens=o.tokens, cost=o.cost)
            for o in executor.record
        ]
        in_price, out_price = _PRICES.get(model, (3.0, 15.0))
        cost = (in_tokens * in_price + out_tokens * out_price) / 1_000_000

        return AgentResult(
            output=envelope.output or final_text,
            verdict=envelope.verdict,
            route=envelope.route,
            needs_approval=envelope.needs_approval,
            tool_calls=tool_calls,
            tokens=in_tokens + out_tokens,
            cost=round(cost, 6),
        )


def _coerce_input(raw: object) -> dict[str, Any]:
    """tool_use.input is already a dict in the SDK, but tolerate a JSON string."""
    if isinstance(raw, dict):
        return raw
    try:
        parsed = json.loads(raw) if isinstance(raw, str) else {}
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}
