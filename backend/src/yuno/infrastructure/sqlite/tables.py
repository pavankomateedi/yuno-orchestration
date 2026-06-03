"""SQLModel table definitions.

Agents and workflows are stored as a JSON `data` blob (the serialized domain
model) plus a few scalar columns for search/filter — faithful to the rich domain
shape without hand-mapping every nested field, and trivially swappable later.
Messages and runs use explicit columns because they're queried/ordered directly.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


class AgentRow(SQLModel, table=True):
    __tablename__ = "agents"

    id: str = Field(primary_key=True)
    name: str = Field(index=True)
    role: str = Field(index=True)
    status: str = Field(index=True)
    data: dict[str, Any] = Field(sa_column=Column(JSON))


class WorkflowRow(SQLModel, table=True):
    __tablename__ = "workflows"

    id: str = Field(primary_key=True)
    name: str = Field(index=True)
    status: str = Field(index=True)
    data: dict[str, Any] = Field(sa_column=Column(JSON))


class MessageRow(SQLModel, table=True):
    __tablename__ = "messages"

    id: int | None = Field(default=None, primary_key=True)
    run_id: str = Field(index=True)
    seq: int
    from_: str = Field(alias="from")
    to: str
    text: str
    tone: str = "neutral"
    tokens: int = 0
    cost: float = 0.0
    loop: bool = False

    model_config = {"populate_by_name": True}


class RunRow(SQLModel, table=True):
    __tablename__ = "runs"

    run_id: str = Field(primary_key=True)
    workflow_id: str = Field(index=True)
    status: str = Field(index=True)
    terminal: str | None = None
    loop_count: int = 0
    steps: int = 0
    total_tokens: int = 0
    total_cost: float = 0.0
    error: str | None = None
    started_at: str = ""  # ISO timestamp, supplied by caller (deterministic in tests)
