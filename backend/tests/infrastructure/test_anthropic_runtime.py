"""AnthropicRuntime drives a real multi-turn tool loop — tested offline with a
FakeModelClient that scripts the SDK's response shape (no network, no key)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tests.conftest import make_agent

from yuno.application.ports import AgentRequest, Runtime
from yuno.domain.enums import Verdict
from yuno.infrastructure.anthropic_runtime import AnthropicRuntime


# ── minimal stand-ins for the Anthropic SDK response objects ─────────────────
@dataclass
class _Text:
    text: str
    type: str = "text"


@dataclass
class _ToolUse:
    id: str
    name: str
    input: dict[str, Any]
    type: str = "tool_use"


@dataclass
class _Usage:
    input_tokens: int = 100
    output_tokens: int = 50


@dataclass
class _Resp:
    content: list[Any]
    stop_reason: str
    usage: _Usage


class FakeModelClient:
    """Replays scripted responses turn by turn and records what it was sent."""

    def __init__(self, responses: list[_Resp]) -> None:
        self._responses = responses
        self._i = 0
        self.calls: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> _Resp:
        self.calls.append(kwargs)
        resp = self._responses[self._i]
        self._i += 1
        return resp


def _runtime(tmp_path: Path, responses: list[_Resp]) -> tuple[AnthropicRuntime, FakeModelClient]:
    client = FakeModelClient(responses)
    return AnthropicRuntime(client=client, workspace_root=tmp_path), client


def test_simple_reply_no_tools(tmp_path: Path) -> None:
    rt, _ = _runtime(tmp_path, [
        _Resp([_Text("Here is your answer.")], "end_turn", _Usage(80, 20)),
    ])
    result = rt.run_agent(AgentRequest(agent=make_agent(tools=[]), inbox="hi", run_id="r1"))
    assert result.output == "Here is your answer."
    assert result.tokens == 100
    assert result.cost > 0  # real token accounting


def test_tool_loop_executes_then_finishes(tmp_path: Path) -> None:
    # Turn 1: model asks for a file_edit. Turn 2: it replies with a verdict.
    agent = make_agent(tools=["file_edit"])
    rt, client = _runtime(tmp_path, [
        _Resp([_ToolUse("tu1", "file_edit", {"path": "out.txt", "content": "done"})],
              "tool_use", _Usage()),
        _Resp([_Text('Shipped.\n```yuno\n{"verdict": "approved"}\n```')],
              "end_turn", _Usage()),
    ])
    result = rt.run_agent(AgentRequest(agent=agent, inbox="write a file", run_id="r2"))

    assert result.verdict is Verdict.APPROVED
    assert result.output == "Shipped."
    # The tool actually ran (recorded as a ToolCall the engine/feed will show).
    assert any(tc.tool == "file_edit" for tc in result.tool_calls)
    # Two model turns: the loop fed the tool result back.
    assert len(client.calls) == 2
    # The second call carried the tool_result back to the model.
    second = client.calls[1]["messages"]
    assert any(
        isinstance(m["content"], list)
        and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in m["content"])
        for m in second
    )


def test_satisfies_runtime_port(tmp_path: Path) -> None:
    rt, _ = _runtime(tmp_path, [_Resp([_Text("x")], "end_turn", _Usage())])
    assert isinstance(rt, Runtime)


def test_loop_is_capped(tmp_path: Path) -> None:
    # Model that always asks for a tool would loop forever — max_turns must stop it.
    agent = make_agent(tools=["shell"])
    always_tool = [
        _Resp([_ToolUse(f"t{i}", "shell", {"command": "echo hi"})], "tool_use", _Usage())
        for i in range(10)
    ]
    rt, client = _runtime(tmp_path, always_tool)
    rt._max_turns = 3
    rt.run_agent(AgentRequest(agent=agent, inbox="loop", run_id="r3"))
    assert len(client.calls) == 3  # stopped at the cap, didn't run dry
