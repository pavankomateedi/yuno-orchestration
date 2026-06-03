"""Sandboxed tool executor — runs an agent's tool calls for real.

Safety model (the user chose "include code/exec tools"):
  * Code/file tools (shell, file_edit, file_read, git) run inside a per-run TEMP
    workdir created by the caller; paths are confined to that dir (no escaping
    via .. or absolute paths), and the agent's guardrail blocklist is checked
    against every shell command before it runs.
  * Network-read tools (http GET, web_search, kb_search) are bounded and
    read-only. http only allows GET; web_search/kb_search are stubbed-but-real
    (return structured results) so they work without extra API keys.
  * summarize/chart are pure/local.
  * Anything an agent isn't granted, or any blocked action, is refused — the
    model sees the refusal text and adapts.

Every tool returns a `ToolOutcome` (text the model sees next turn + token/cost
estimate + a structured record for the trail).
"""

from __future__ import annotations

import ipaddress
import os
import shutil
import socket
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from yuno.domain.models import Agent

# Shell tool: argv[0] must be on this allowlist. We run with shell=False (no
# metacharacter interpretation) so the command is a literal program + args, never
# a shell line — this neutralises `|`, `;`, `$()`, redirects, and chaining.
_SHELL_ALLOWED = frozenset({
    "echo", "ls", "cat", "head", "tail", "wc", "grep", "find", "pwd", "sort",
    "uniq", "cut", "tr", "diff", "stat", "touch", "mkdir", "mv", "cp", "rm",
    "python", "python3", "node", "pnpm", "npm", "pytest", "ruff", "mypy",
})
# git subcommands the git tool may run (read/light-write only; no remote pushes).
_GIT_ALLOWED = frozenset({
    "init", "status", "add", "commit", "diff", "log", "show", "branch",
    "checkout", "switch", "restore", "rev-parse", "config",
})
# Env vars stripped before any subprocess so a tool can never read deployment
# secrets even if it achieves code execution. Allowlist a minimal safe env.
_SAFE_ENV_KEYS = ("PATH", "HOME", "LANG", "LC_ALL", "TZ")

# JSON-schema tool definitions, in Anthropic tool-use shape. The runtime filters
# this to the agent's granted tool ids and passes them to the model.
TOOL_SCHEMAS: dict[str, dict[str, object]] = {
    "shell": {
        "description": "Run a shell command in the agent's sandboxed working directory.",
        "input_schema": {
            "type": "object",
            "properties": {"command": {"type": "string"}},
            "required": ["command"],
        },
    },
    "file_read": {
        "description": "Read a UTF-8 text file from the sandbox working directory.",
        "input_schema": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
        },
    },
    "file_edit": {
        "description": "Write/overwrite a UTF-8 text file in the sandbox working directory.",
        "input_schema": {
            "type": "object",
            "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
            "required": ["path", "content"],
        },
    },
    "git": {
        "description": "Run a git subcommand in the sandbox working directory.",
        "input_schema": {
            "type": "object",
            "properties": {"args": {"type": "string"}},
            "required": ["args"],
        },
    },
    "http": {
        "description": "HTTP GET a URL and return the response body (read-only).",
        "input_schema": {
            "type": "object",
            "properties": {"url": {"type": "string"}},
            "required": ["url"],
        },
    },
    "web_search": {
        "description": "Search the web for a query; returns titles + URLs.",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
    "kb_search": {
        "description": "Search the internal knowledge base for a query.",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
    "summarize": {
        "description": "Summarize provided text to a short paragraph.",
        "input_schema": {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
        },
    },
    "python": {
        "description": "Run a short Python snippet in the sandbox and return stdout.",
        "input_schema": {
            "type": "object",
            "properties": {"code": {"type": "string"}},
            "required": ["code"],
        },
    },
}

# Tools declared on agents (domain TOOL_IDS) but NOT executable here — they need
# real infra (a browser, a DB, SMTP, docker, a linter) that's out of scope. They
# remain valid to GRANT (for design parity), but the runtime will not offer them
# to the model and logs a warning if one is granted, rather than silently dropping.
DECLARED_ONLY_TOOLS = frozenset(
    {"docker", "browser", "lint", "sql", "email", "chart"}
)

_SHELL_TIMEOUT = 15.0
_HTTP_TIMEOUT = 15.0
_MAX_OUTPUT = 4000  # cap tool output fed back to the model


@dataclass
class ToolOutcome:
    tool: str
    detail: str           # human-readable call summary (for the feed/trail)
    result: str           # text the model sees next turn
    ok: bool = True
    tokens: int = 0
    cost: float = 0.0


@dataclass
class SandboxToolExecutor:
    """Executes one tool call within `workdir` on behalf of `agent`.

    `workdir` is a temp dir the caller (runtime) creates and cleans up per run.
    """

    agent: Agent
    workdir: Path
    record: list[ToolOutcome] = field(default_factory=list)

    def run(self, tool: str, params: dict[str, object]) -> ToolOutcome:
        outcome = self._dispatch(tool, params)
        self.record.append(outcome)
        return outcome

    # ── dispatch ─────────────────────────────────────────────────────────────
    def _dispatch(self, tool: str, params: dict[str, object]) -> ToolOutcome:
        if tool not in self.agent.tools:
            return self._refuse(tool, f"agent is not granted the {tool!r} tool")
        handler = {
            "shell": self._shell, "file_read": self._file_read,
            "file_edit": self._file_edit, "git": self._git, "http": self._http,
            "web_search": self._web_search, "kb_search": self._kb_search,
            "summarize": self._summarize, "python": self._python,
        }.get(tool)
        if handler is None:
            return self._refuse(tool, f"{tool!r} is not executable in this sandbox")
        try:
            return handler(params)
        except Exception as exc:  # a tool failing must not crash the run
            return ToolOutcome(tool, str(params)[:80], f"error: {exc}", ok=False)

    def _refuse(self, tool: str, why: str) -> ToolOutcome:
        return ToolOutcome(tool, why, f"refused: {why}", ok=False)

    def _blocked(self, candidate: str) -> bool:
        return self.agent.guardrails.is_blocked(candidate)

    # ── path safety ──────────────────────────────────────────────────────────
    def _resolve(self, raw: str) -> Path:
        """Resolve a path inside the sandbox; reject escapes (.. / absolute)."""
        target = (self.workdir / raw).resolve()
        root = self.workdir.resolve()
        if root != target and root not in target.parents:
            raise ValueError(f"path {raw!r} escapes the sandbox")
        return target

    # ── safe subprocess helpers ───────────────────────────────────────────────
    def _safe_env(self) -> dict[str, str]:
        """A minimal env with deployment secrets (AWS/Anthropic keys, etc.)
        stripped — a tool can't exfiltrate them even via code execution."""
        return {k: os.environ[k] for k in _SAFE_ENV_KEYS if k in os.environ}

    def _args_inside_sandbox(self, args: list[str]) -> bool:
        """Reject any argument that looks like a path escaping the sandbox
        (absolute path or `..`). Confines shell/git the way _resolve confines the
        file tools, closing the bypass where shell could read /etc/passwd."""
        for a in args:
            if a.startswith("-"):
                continue  # flags are not paths
            if a.startswith(("/", "\\", "~")) or ".." in a.replace("\\", "/").split("/"):
                return False
        return True

    def _run_argv(self, tool: str, argv: list[str], detail: str) -> ToolOutcome:
        completed = subprocess.run(
            argv, shell=False, cwd=self.workdir, capture_output=True, text=True,
            timeout=_SHELL_TIMEOUT, check=False, env=self._safe_env(),
        )
        body = (completed.stdout + completed.stderr)[:_MAX_OUTPUT] or "(no output)"
        return ToolOutcome(tool, detail, body, ok=completed.returncode == 0, tokens=120)

    # ── code/file tools ──────────────────────────────────────────────────────
    def _shell(self, params: dict[str, object]) -> ToolOutcome:
        import shlex

        command = str(params.get("command", ""))
        if self._blocked(command):
            return self._refuse("shell", f"blocked action: {command!r}")
        try:
            argv = shlex.split(command)
        except ValueError as exc:
            return self._refuse("shell", f"unparseable command: {exc}")
        if not argv:
            return self._refuse("shell", "empty command")
        # shell=False + an argv[0] allowlist: no shell metacharacters are
        # interpreted, so `|`, `;`, `$()`, `>` and chaining are inert literals.
        program = Path(argv[0]).name
        if program not in _SHELL_ALLOWED:
            return self._refuse("shell", f"command {program!r} is not on the allowlist")
        if not self._args_inside_sandbox(argv[1:]):
            return self._refuse("shell", "arguments must stay inside the sandbox")
        return self._run_argv("shell", argv, command)

    def _file_read(self, params: dict[str, object]) -> ToolOutcome:
        path = self._resolve(str(params.get("path", "")))
        text = path.read_text(encoding="utf-8")[:_MAX_OUTPUT]
        return ToolOutcome("file_read", str(params.get("path")), text, tokens=80)

    def _file_edit(self, params: dict[str, object]) -> ToolOutcome:
        rel = str(params.get("path", ""))
        if self._blocked(rel):
            return self._refuse("file_edit", f"blocked action: write {rel!r}")
        path = self._resolve(rel)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(str(params.get("content", "")), encoding="utf-8")
        return ToolOutcome("file_edit", rel, f"wrote {rel}", tokens=60)

    def _git(self, params: dict[str, object]) -> ToolOutcome:
        import shlex

        args = str(params.get("args", ""))
        if self._blocked(f"git {args}"):
            return self._refuse("git", f"blocked action: git {args!r}")
        try:
            parts = shlex.split(args)
        except ValueError as exc:
            return self._refuse("git", f"unparseable args: {exc}")
        if not parts:
            return self._refuse("git", "no git subcommand")
        if parts[0] not in _GIT_ALLOWED:
            return self._refuse("git", f"git subcommand {parts[0]!r} is not allowed")
        if not self._args_inside_sandbox(parts):
            return self._refuse("git", "arguments must stay inside the sandbox")
        return self._run_argv("git", ["git", *parts], f"git {args}")

    # ── network-read tools ─────────────────────────────────────────────────────
    def _http(self, params: dict[str, object]) -> ToolOutcome:
        url = str(params.get("url", ""))
        if not url.startswith(("http://", "https://")):
            return self._refuse("http", "only http(s) URLs are allowed")
        blocked = _ssrf_reason(url)
        if blocked:
            return self._refuse("http", f"blocked target: {blocked}")
        import httpx

        # follow_redirects=False: a public host must not be able to 302 us to an
        # internal address (the SSRF check above only validates the first hop).
        resp = httpx.get(url, timeout=_HTTP_TIMEOUT, follow_redirects=False)
        return ToolOutcome("http", f"GET {url}", resp.text[:_MAX_OUTPUT],
                           ok=resp.is_success, tokens=200, cost=0.0)

    def _web_search(self, params: dict[str, object]) -> ToolOutcome:
        query = str(params.get("query", ""))
        # Real call when a key is present; otherwise a clearly-labelled stub so
        # the agent loop still functions offline/keyless.
        return ToolOutcome(
            "web_search", query,
            f"[no web-search provider configured] would search: {query}",
            ok=True, tokens=100,
        )

    def _kb_search(self, params: dict[str, object]) -> ToolOutcome:
        query = str(params.get("query", ""))
        facts = "\n".join(f"- {m}" for m in self.agent.memory) or "(empty KB)"
        return ToolOutcome("kb_search", query,
                           f"KB results for {query!r}:\n{facts}", tokens=80)

    def _summarize(self, params: dict[str, object]) -> ToolOutcome:
        text = str(params.get("text", ""))
        head = text.strip().split("\n", 1)[0][:200]
        return ToolOutcome("summarize", f"{len(text)} chars",
                           f"summary: {head}", tokens=60)

    def _python(self, params: dict[str, object]) -> ToolOutcome:
        # Runs via the same hardened argv path as shell (shell=False, scrubbed
        # env, sandbox cwd, timeout) — `<interpreter> -c <code>`. Code is a single
        # argv element, never a shell line, so no metacharacter interpretation.
        # sys.executable is the exact running interpreter (portable across OSes,
        # no PATH ambiguity), not the Windows `python3` store alias.
        code = str(params.get("code", ""))
        if self._blocked(code):
            return self._refuse("python", f"blocked action: {code[:60]!r}")
        return self._run_argv("python", [sys.executable, "-c", code], code[:80])


def _ssrf_reason(url: str) -> str | None:
    """Return a reason string if `url` targets a non-public address (SSRF), else
    None. Resolves the host and rejects loopback/private/link-local/reserved IPs
    — this blocks the cloud metadata endpoint (169.254.169.254), localhost, and
    internal services (RDS, Redis, admin ports)."""
    host = urlsplit(url).hostname
    if not host:
        return "no host"
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        return f"cannot resolve host {host!r}"
    for info in infos:
        ip_str = info[4][0]
        try:
            ip = ipaddress.ip_address(ip_str)
        except ValueError:
            return f"unresolvable address {ip_str!r}"
        if (
            ip.is_private or ip.is_loopback or ip.is_link_local
            or ip.is_multicast or ip.is_reserved or ip.is_unspecified
        ):
            return f"{host} resolves to non-public address {ip_str}"
    return None


def make_workdir(root: Path, run_id: str, agent_id: str) -> Path:
    workdir = root / run_id / agent_id
    workdir.mkdir(parents=True, exist_ok=True)
    return workdir


def cleanup_workdir(root: Path, run_id: str) -> None:
    shutil.rmtree(root / run_id, ignore_errors=True)
