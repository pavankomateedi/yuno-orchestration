"""Materialize an OpenClaw agent workspace from a Yuno domain Agent.

OpenClaw reads an agent's behaviour from markdown files in a workspace dir
(SOUL.md = identity/personality, AGENTS.md = operating rules, MEMORY.md =
persisted facts, TOOLS.md = granted tools). We render the domain Agent into those
files so the *same* config the UI edits drives the real runtime — no second copy.
"""

from __future__ import annotations

from pathlib import Path

from yuno.domain.models import Agent

# Agents emit a trailing fenced ```yuno {...}``` block so the orchestrator can read
# a structured decision (verdict/route/tool intent) out of a natural-language turn.
# This is the contract the workspace asks every agent to honour.
CONTROL_ENVELOPE_INSTRUCTION = """\
## Replying to the orchestrator

Write your natural reply first. If your turn produces a routing decision (for
example a reviewer approving or rejecting), append a final fenced block exactly
like this (and nothing after it):

```yuno
{"verdict": "approved" | "rejected" | null,
 "route": "<edge label or target node id>" | null,
 "needs_approval": false,
 "tool_calls": [{"tool": "<tool id>", "detail": "<what you did>"}]}
```

Omit the block entirely if your turn has no decision and used no tools.
"""


def _soul_md(agent: Agent) -> str:
    return f"# Soul\n\nYou are {agent.name}, {agent.role}.\n\n{agent.prompt}\n"


def _agents_md(agent: Agent) -> str:
    skills = "\n".join(f"- {s}" for s in agent.skills) or "- (none)"
    return (
        f"# Operating rules for {agent.name}\n\n"
        f"Autonomy: {agent.autonomy.value}\n\n"
        f"## Skills\n{skills}\n\n"
        f"{CONTROL_ENVELOPE_INSTRUCTION}"
    )


def _memory_md(agent: Agent) -> str:
    facts = "\n".join(f"- {m}" for m in agent.memory) or "- (no persisted facts yet)"
    return f"# Memory\n\n{facts}\n"


def _tools_md(agent: Agent) -> str:
    tools = "\n".join(f"- {t}" for t in agent.tools) or "- (no tools granted)"
    return f"# Granted tools\n\n{tools}\n"


def materialize_workspace(agent: Agent, workspace_root: Path) -> Path:
    """Write the agent's workspace under `workspace_root/<agent.id>` and return it.

    Idempotent: overwrites the markdown so edits to the agent config propagate.
    """
    workspace = workspace_root / agent.id
    workspace.mkdir(parents=True, exist_ok=True)
    (workspace / "SOUL.md").write_text(_soul_md(agent), encoding="utf-8")
    (workspace / "AGENTS.md").write_text(_agents_md(agent), encoding="utf-8")
    (workspace / "MEMORY.md").write_text(_memory_md(agent), encoding="utf-8")
    (workspace / "TOOLS.md").write_text(_tools_md(agent), encoding="utf-8")
    return workspace
