"""Closed enumerations from the design data model (design/data.jsx)."""

from __future__ import annotations

from enum import StrEnum


class AgentStatus(StrEnum):
    RUNNING = "running"
    IDLE = "idle"
    PAUSED = "paused"
    ERROR = "error"
    NEEDS_APPROVAL = "needs_approval"


class Autonomy(StrEnum):
    """How much an agent may do without a human in the loop."""

    AUTONOMOUS = "autonomous"
    SUPERVISED = "supervised"
    MANUAL = "manual"


class ModelId(StrEnum):
    CLAUDE_OPUS_4 = "claude-opus-4"
    CLAUDE_SONNET_4 = "claude-sonnet-4"
    GPT_4O = "gpt-4o"
    LLAMA_3_3_70B = "llama-3.3-70b"


class Channel(StrEnum):
    WHATSAPP = "whatsapp"
    TELEGRAM = "telegram"
    SLACK = "slack"


class ScheduleMode(StrEnum):
    EVENT = "event"
    CRON = "cron"
    INTERVAL = "interval"


class NodeKind(StrEnum):
    TRIGGER = "trigger"
    AGENT = "agent"
    CONDITION = "condition"
    OUTPUT = "output"


class EdgeTone(StrEnum):
    """Colours a workflow edge and encodes routing semantics at a condition."""

    OK = "ok"          # approved / success path
    BAD = "bad"        # rejected / escalation path
    NEUTRAL = "neutral"


class Verdict(StrEnum):
    """A reviewing agent's decision, consumed by a downstream condition node."""

    APPROVED = "approved"
    REJECTED = "rejected"


# Tool ids the runtime may execute (design/data.jsx TOOL_LIB).
TOOL_IDS: frozenset[str] = frozenset(
    {
        "shell", "file_edit", "file_read", "git", "docker", "http", "web_search",
        "browser", "lint", "sql", "python", "kb_search", "email", "summarize", "chart",
    }
)
