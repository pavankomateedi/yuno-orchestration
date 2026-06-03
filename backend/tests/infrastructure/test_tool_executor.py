"""Sandboxed tool executor: real execution, path confinement, guardrail refusals."""

from __future__ import annotations

from pathlib import Path

from tests.conftest import make_agent

from yuno.infrastructure.tools.executor import SandboxToolExecutor


def _exec(
    tmp_path: Path, tools: list[str], blocked: list[str] | None = None
) -> SandboxToolExecutor:
    agent = make_agent(tools=tools, guardrails={"cost_cap": 5.0, "blocked": blocked or []})
    return SandboxToolExecutor(agent=agent, workdir=tmp_path)


def test_file_edit_then_read_roundtrips(tmp_path: Path) -> None:
    ex = _exec(tmp_path, ["file_edit", "file_read"])
    ex.run("file_edit", {"path": "notes.txt", "content": "hello sandbox"})
    out = ex.run("file_read", {"path": "notes.txt"})
    assert out.ok and out.result == "hello sandbox"


def test_shell_runs_in_sandbox(tmp_path: Path) -> None:
    ex = _exec(tmp_path, ["shell"])
    out = ex.run("shell", {"command": "echo orchestrated"})
    assert out.ok and "orchestrated" in out.result


def test_ungranted_tool_is_refused(tmp_path: Path) -> None:
    ex = _exec(tmp_path, ["file_read"])  # shell NOT granted
    out = ex.run("shell", {"command": "echo nope"})
    assert not out.ok and "not granted" in out.result


def test_blocked_shell_command_is_refused_before_running(tmp_path: Path) -> None:
    # A guardrail-blocked command is refused even when it would otherwise pass
    # the allowlist + sandbox checks (rm of an in-sandbox file).
    (tmp_path / "victim").write_text("x", encoding="utf-8")
    ex = _exec(tmp_path, ["shell"], blocked=["rm "])
    out = ex.run("shell", {"command": "rm victim"})
    assert not out.ok and "blocked action" in out.result
    assert (tmp_path / "victim").exists()  # truly didn't run


def test_path_escape_is_rejected(tmp_path: Path) -> None:
    ex = _exec(tmp_path, ["file_read"])
    out = ex.run("file_read", {"path": "../../etc/passwd"})
    assert not out.ok and "escape" in out.result.lower()


def test_http_rejects_non_http_scheme(tmp_path: Path) -> None:
    ex = _exec(tmp_path, ["http"])
    out = ex.run("http", {"url": "file:///etc/passwd"})
    assert not out.ok and "http(s)" in out.result


def test_kb_search_returns_agent_memory(tmp_path: Path) -> None:
    agent = make_agent(tools=["kb_search"], memory=["Refund window is 30 days"])
    ex = SandboxToolExecutor(agent=agent, workdir=tmp_path)
    out = ex.run("kb_search", {"query": "refund"})
    assert out.ok and "30 days" in out.result


# ── security hardening (shell=False + allowlist + path confinement + env) ─────

def test_shell_metacharacters_do_not_chain(tmp_path: Path) -> None:
    # shell=False: a pipe-to-shell injection is an inert literal arg to echo,
    # never a second command. The sentinel file must NOT be created.
    ex = _exec(tmp_path, ["shell"])
    ex.run("shell", {"command": "echo hi | touch pwned"})
    assert not (tmp_path / "pwned").exists()


def test_shell_rejects_command_not_on_allowlist(tmp_path: Path) -> None:
    ex = _exec(tmp_path, ["shell"])
    out = ex.run("shell", {"command": "curl http://evil.test"})
    assert not out.ok and "allowlist" in out.result


def test_shell_blocks_python_dash_c_rce(tmp_path: Path) -> None:
    # python is allowed, but reading an absolute path escapes the sandbox.
    ex = _exec(tmp_path, ["shell"])
    out = ex.run("shell", {"command": "cat /etc/passwd"})
    assert not out.ok and "sandbox" in out.result


def test_shell_cannot_read_secrets_from_env(tmp_path: Path) -> None:
    # Even an allowed program runs with a scrubbed env — deployment secrets gone.
    import os
    os.environ["ANTHROPIC_API_KEY"] = "sk-ant-secret"
    snippet = "import os;print(os.environ.get('ANTHROPIC_API_KEY','MISSING'))"
    try:
        ex = _exec(tmp_path, ["shell"])
        out = ex.run("shell", {"command": f'python -c "{snippet}"'})
        assert "sk-ant-secret" not in out.result
    finally:
        del os.environ["ANTHROPIC_API_KEY"]


def test_git_rejects_disallowed_subcommand(tmp_path: Path) -> None:
    ex = _exec(tmp_path, ["git"])
    out = ex.run("git", {"args": "push origin main"})
    assert not out.ok and "not allowed" in out.result


def test_http_blocks_imds_metadata_endpoint(tmp_path: Path) -> None:
    ex = _exec(tmp_path, ["http"])
    out = ex.run("http", {"url": "http://169.254.169.254/latest/meta-data/"})
    assert not out.ok and "blocked target" in out.result


def test_http_blocks_localhost(tmp_path: Path) -> None:
    ex = _exec(tmp_path, ["http"])
    out = ex.run("http", {"url": "http://localhost:8000/api/agents"})
    assert not out.ok and "blocked target" in out.result


def test_python_tool_executes_in_sandbox(tmp_path: Path) -> None:
    ex = _exec(tmp_path, ["python"])
    out = ex.run("python", {"code": "print(6 * 7)"})
    assert out.ok and "42" in out.result


def test_every_tool_id_is_executable_or_explicitly_declared_only() -> None:
    # Enforce the partition: every domain tool id is either runnable (TOOL_SCHEMAS)
    # or intentionally declared-only (DECLARED_ONLY_TOOLS) — no silent third state
    # where a grantable tool is neither offered to the model nor flagged.
    from yuno.domain.enums import TOOL_IDS
    from yuno.infrastructure.tools.executor import (
        DECLARED_ONLY_TOOLS,
        TOOL_SCHEMAS,
    )

    covered = set(TOOL_SCHEMAS) | set(DECLARED_ONLY_TOOLS)
    assert covered == set(TOOL_IDS), f"tool drift: {set(TOOL_IDS) ^ covered}"
    # And the two sets don't overlap (a tool is one or the other, not both).
    assert not (set(TOOL_SCHEMAS) & set(DECLARED_ONLY_TOOLS))
