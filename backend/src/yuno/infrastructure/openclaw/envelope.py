"""Parse an OpenClaw `--json` turn into a Yuno `AgentResult`.

Two unknowns are isolated here so they're easy to confirm/fix against a real
install, and can't leak elsewhere:

1. OpenClaw's exact `--json` field names. `extract_reply` tries the documented-ish
   candidates and tolerates line-delimited JSON, falling back to raw stdout. If a
   future OpenClaw version pins the schema, only this function changes.
2. How a turn carries a routing decision. That's a Yuno convention we own: the
   agent appends a fenced ```yuno {...}``` block (see workspace.AGENTS.md), parsed
   by `parse_control_envelope`.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from yuno.application.ports import AgentResult, ToolCall
from yuno.domain.enums import Verdict

# Candidate keys for the human-facing reply text in OpenClaw's JSON, best-effort.
_REPLY_KEYS = ("output", "text", "reply", "message", "response", "content")
_ENVELOPE_RE = re.compile(r"```yuno\s*(\{.*?\})\s*```", re.DOTALL)


@dataclass(frozen=True)
class Usage:
    tokens: int = 0
    cost: float = 0.0


@dataclass(frozen=True)
class ControlEnvelope:
    output: str
    verdict: Verdict | None = None
    route: str | None = None
    needs_approval: bool = False
    tool_calls: list[ToolCall] = field(default_factory=list)


def _coerce_dicts(stdout: str) -> list[dict[str, object]]:
    """Return JSON objects from stdout, tolerating either a single object or
    line-delimited JSON (OpenClaw emits one event per line for some commands)."""
    text = stdout.strip()
    if not text:
        return []
    try:
        loaded = json.loads(text)
        return loaded if isinstance(loaded, list) else [loaded]
    except json.JSONDecodeError:
        pass
    dicts: list[dict[str, object]] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            dicts.append(obj)
    return dicts


def _usage_from(obj: dict[str, object]) -> Usage:
    usage = obj.get("usage")
    tokens = 0
    cost = 0.0
    cost_found = False  # track presence, not truthiness — a real 0.0 must win
    if isinstance(usage, dict):
        for key in ("total_tokens", "tokens"):
            value = usage.get(key)
            if isinstance(value, int | float):
                tokens = int(value)
                break
        else:
            inp = usage.get("input_tokens", 0)
            out = usage.get("output_tokens", 0)
            if isinstance(inp, int | float) and isinstance(out, int | float):
                tokens = int(inp) + int(out)
        usage_cost = usage.get("cost")
        if isinstance(usage_cost, int | float):
            cost = float(usage_cost)
            cost_found = True
    if not cost_found:
        obj_cost = obj.get("cost")
        if isinstance(obj_cost, int | float):
            cost = float(obj_cost)
    return Usage(tokens=tokens, cost=cost)


def extract_reply(stdout: str) -> tuple[str, Usage]:
    """Pull the reply text and usage out of OpenClaw stdout.

    Falls back to the raw text when stdout isn't the expected JSON, so a plain-text
    runtime still works (degraded: no usage figures) rather than crashing.
    """
    objs = _coerce_dicts(stdout)
    if not objs:
        return stdout.strip(), Usage()

    reply = ""
    for obj in reversed(objs):  # last event usually holds the final reply
        for key in _REPLY_KEYS:
            value = obj.get(key)
            if isinstance(value, str) and value.strip():
                reply = value
                break
        if reply:
            usage = _usage_from(obj)
            return reply, usage
    # JSON present but no recognized reply key — surface the raw payload, don't hide it.
    return stdout.strip(), _usage_from(objs[-1])


def parse_control_envelope(reply: str) -> ControlEnvelope:
    """Split a reply into its human text and the optional ```yuno {...}``` block."""
    match = _ENVELOPE_RE.search(reply)
    if not match:
        return ControlEnvelope(output=reply.strip())

    output = (reply[: match.start()] + reply[match.end():]).strip()
    try:
        data = json.loads(match.group(1))
    except json.JSONDecodeError:
        return ControlEnvelope(output=reply.strip())  # malformed block: keep text whole

    return ControlEnvelope(
        output=output,
        verdict=_to_verdict(data.get("verdict")),
        route=data.get("route") if isinstance(data.get("route"), str) else None,
        needs_approval=bool(data.get("needs_approval", False)),
        tool_calls=_to_tool_calls(data.get("tool_calls")),
    )


def _to_verdict(value: object) -> Verdict | None:
    if isinstance(value, str):
        try:
            return Verdict(value.lower())
        except ValueError:
            return None
    return None


def _to_tool_calls(value: object) -> list[ToolCall]:
    if not isinstance(value, list):
        return []
    calls: list[ToolCall] = []
    for item in value:
        if isinstance(item, dict) and isinstance(item.get("tool"), str):
            calls.append(
                ToolCall(
                    tool=item["tool"],
                    detail=str(item.get("detail", "")),
                    tokens=int(_number(item.get("tokens"))),
                    cost=_number(item.get("cost")),
                )
            )
    return calls


def _number(value: object) -> float:
    return float(value) if isinstance(value, int | float) else 0.0


def to_agent_result(stdout: str) -> AgentResult:
    """Full pipeline: OpenClaw stdout -> AgentResult the workflow engine consumes."""
    reply, usage = extract_reply(stdout)
    envelope = parse_control_envelope(reply)
    tool_tokens = sum(c.tokens for c in envelope.tool_calls)
    tool_cost = sum(c.cost for c in envelope.tool_calls)
    return AgentResult(
        output=envelope.output,
        verdict=envelope.verdict,
        route=envelope.route,
        needs_approval=envelope.needs_approval,
        tool_calls=envelope.tool_calls,
        tokens=max(usage.tokens, tool_tokens),
        cost=max(usage.cost, tool_cost),
    )
