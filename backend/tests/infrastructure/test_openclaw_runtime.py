"""OpenClawRuntime offline: command construction, workspace materialization, and
drop-in use as the Runtime port — all without the real binary (fake runner)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from tests.conftest import FakeCommandRunner, make_agent

from yuno.application.ports import AgentRequest, Runtime
from yuno.application.workflow_engine import RunStatus, WorkflowEngine
from yuno.domain.enums import ModelId
from yuno.infrastructure.fakes import InMemoryAgentRepository, InMemoryMessageStore
from yuno.infrastructure.openclaw.runtime import OpenClawError, OpenClawRuntime


def _reply(text: str, **usage: object) -> str:
    return json.dumps({"output": text, "usage": usage or {"total_tokens": 0, "cost": 0}})


def test_satisfies_runtime_port(tmp_path: Path) -> None:
    runtime = OpenClawRuntime(tmp_path, runner=FakeCommandRunner({}))
    assert isinstance(runtime, Runtime)


def test_builds_expected_command(tmp_path: Path) -> None:
    runner = FakeCommandRunner({"atlas": [_reply("done")]})
    runtime = OpenClawRuntime(tmp_path, runner=runner)
    agent = make_agent(id="atlas", model=ModelId.CLAUDE_OPUS_4)

    runtime.run_agent(AgentRequest(agent=agent, inbox="build it", run_id="r1"))

    cmd = runner.commands[0]
    assert cmd[:2] == ["openclaw", "agent"]
    assert "--agent" in cmd and cmd[cmd.index("--agent") + 1] == "atlas"
    assert cmd[cmd.index("--message") + 1] == "build it"
    assert cmd[cmd.index("--model") + 1] == "anthropic/claude-opus-4"
    assert "--json" in cmd and "--local" in cmd


def test_materializes_workspace_from_agent(tmp_path: Path) -> None:
    runner = FakeCommandRunner({"atlas": [_reply("ok")]})
    runtime = OpenClawRuntime(tmp_path, runner=runner)
    agent = make_agent(id="atlas", prompt="You write tested code.", memory=["uses pnpm"])

    runtime.run_agent(AgentRequest(agent=agent, inbox="hi", run_id="r1"))

    ws = tmp_path / "atlas"
    assert "You write tested code." in (ws / "SOUL.md").read_text(encoding="utf-8")
    assert "uses pnpm" in (ws / "MEMORY.md").read_text(encoding="utf-8")
    # The control-envelope contract must be taught to the agent.
    assert "```yuno" in (ws / "AGENTS.md").read_text(encoding="utf-8")


def test_parses_reply_into_agent_result(tmp_path: Path) -> None:
    runner = FakeCommandRunner({"atlas": [_reply("the diff", total_tokens=42, cost=0.05)]})
    runtime = OpenClawRuntime(tmp_path, runner=runner)
    result = runtime.run_agent(
        AgentRequest(agent=make_agent(id="atlas"), inbox="x", run_id="r1")
    )
    assert result.output == "the diff"
    assert result.tokens == 42
    assert result.cost == 0.05


def test_nonzero_exit_raises_openclaw_error(tmp_path: Path) -> None:
    runner = FakeCommandRunner({"atlas": [""]}, returncode=1)
    runtime = OpenClawRuntime(tmp_path, runner=runner)
    with pytest.raises(OpenClawError, match="exited 1"):
        runtime.run_agent(AgentRequest(agent=make_agent(id="atlas"), inbox="x", run_id="r1"))


def test_drives_the_workflow_engine_as_a_drop_in_runtime(tmp_path: Path) -> None:
    # The whole point of the port: the real-runtime adapter runs the engine exactly
    # as the fake does. A diff produces an approval envelope; the run completes.
    from tests.conftest import linear_workflow

    approval = json.dumps({
        "output": 'Shipped.\n\n```yuno\n{"verdict": "approved"}\n```',
        "usage": {"total_tokens": 10, "cost": 0.01},
    })
    runner = FakeCommandRunner({"atlas": [approval]})
    runtime = OpenClawRuntime(tmp_path, runner=runner)
    engine = WorkflowEngine(
        runtime, InMemoryAgentRepository([make_agent()]), InMemoryMessageStore()
    )

    run = engine.execute(linear_workflow(), "go", run_id="r1")

    assert run.status is RunStatus.COMPLETED
    assert run.terminal == "Done"
    assert run.total_cost == 0.01
