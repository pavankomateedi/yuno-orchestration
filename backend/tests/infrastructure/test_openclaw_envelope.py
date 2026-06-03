"""Parsing OpenClaw stdout into an AgentResult. These pin down the two uncertain
seams (OpenClaw's JSON shape, our control envelope) so a real-install mismatch
shows up as a failing parser test, not a silent runtime bug."""

from __future__ import annotations

import json

from yuno.domain.enums import Verdict
from yuno.infrastructure.openclaw.envelope import (
    extract_reply,
    parse_control_envelope,
    to_agent_result,
)


class TestExtractReply:
    def test_single_json_object_with_usage(self) -> None:
        stdout = json.dumps({"output": "hello", "usage": {"total_tokens": 50, "cost": 0.01}})
        reply, usage = extract_reply(stdout)
        assert reply == "hello"
        assert (usage.tokens, usage.cost) == (50, 0.01)

    def test_input_output_tokens_are_summed(self) -> None:
        stdout = json.dumps({"text": "hi", "usage": {"input_tokens": 30, "output_tokens": 20}})
        _, usage = extract_reply(stdout)
        assert usage.tokens == 50

    def test_line_delimited_json_takes_last_reply(self) -> None:
        stdout = "\n".join([
            json.dumps({"event": "start"}),
            json.dumps({"reply": "final answer", "usage": {"tokens": 7}}),
        ])
        reply, usage = extract_reply(stdout)
        assert reply == "final answer"
        assert usage.tokens == 7

    def test_plain_text_falls_back_to_raw(self) -> None:
        # A non-JSON runtime still works, just without usage figures.
        reply, usage = extract_reply("just text, no json")
        assert reply == "just text, no json"
        assert usage.tokens == 0


class TestControlEnvelope:
    def test_parses_verdict_route_and_tools(self) -> None:
        reply = (
            "Looks good to me.\n\n"
            '```yuno\n{"verdict": "approved", "route": "n_vector", '
            '"tool_calls": [{"tool": "lint", "detail": "0 warnings"}]}\n```'
        )
        env = parse_control_envelope(reply)
        assert env.output == "Looks good to me."
        assert env.verdict is Verdict.APPROVED
        assert env.route == "n_vector"
        assert [c.tool for c in env.tool_calls] == ["lint"]

    def test_no_block_keeps_whole_text_as_output(self) -> None:
        env = parse_control_envelope("plain reply with no decision")
        assert env.output == "plain reply with no decision"
        assert env.verdict is None

    def test_malformed_block_does_not_crash(self) -> None:
        env = parse_control_envelope("text\n```yuno\n{not valid json}\n```")
        assert env.verdict is None
        assert "text" in env.output


class TestToAgentResult:
    def test_maps_full_turn(self) -> None:
        stdout = json.dumps({
            "output": 'Rejected.\n\n```yuno\n{"verdict": "rejected"}\n```',
            "usage": {"total_tokens": 100, "cost": 0.02},
        })
        result = to_agent_result(stdout)
        assert result.verdict is Verdict.REJECTED
        assert result.output == "Rejected."
        assert result.tokens == 100
        assert result.cost == 0.02

    def test_tool_usage_floors_reported_usage(self) -> None:
        # When the envelope's tool costs exceed the top-level usage, we keep the
        # larger so cost-cap guardrails can't be under-counted.
        stdout = json.dumps({
            "output": '```yuno\n{"tool_calls": [{"tool": "shell", "detail": "x", '
            '"tokens": 500, "cost": 0.5}]}\n```',
            "usage": {"total_tokens": 10, "cost": 0.001},
        })
        result = to_agent_result(stdout)
        assert result.tokens == 500
        assert result.cost == 0.5
