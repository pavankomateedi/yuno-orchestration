"""SQLite-backed implementations of the repository/store ports."""

from __future__ import annotations

from collections.abc import Callable

from sqlmodel import Session, col, select

from yuno.application.runs import RunSummary
from yuno.application.workflow_engine import RunResult
from yuno.domain.errors import NotFoundError
from yuno.domain.messaging import Message
from yuno.domain.models import Agent, Workflow
from yuno.infrastructure.sqlite.mappers import (
    agent_to_row,
    message_to_row,
    row_to_agent,
    row_to_message,
    row_to_workflow,
    workflow_to_row,
)
from yuno.infrastructure.sqlite.tables import AgentRow, MessageRow, RunRow, WorkflowRow

MakeSession = Callable[[], Session]


class SqliteAgentRepository:
    def __init__(self, make_session: MakeSession) -> None:
        self._make_session = make_session

    def add(self, agent: Agent) -> Agent:
        with self._make_session() as session:
            session.add(agent_to_row(agent))
            session.commit()
        return agent

    def get(self, agent_id: str) -> Agent:
        with self._make_session() as session:
            row = session.get(AgentRow, agent_id)
            if row is None:
                raise NotFoundError(f"no agent {agent_id!r}")
            return row_to_agent(row)

    def list(self) -> list[Agent]:
        with self._make_session() as session:
            return [row_to_agent(r) for r in session.exec(select(AgentRow)).all()]

    def update(self, agent: Agent) -> Agent:
        with self._make_session() as session:
            row = session.get(AgentRow, agent.id)
            if row is None:
                raise NotFoundError(f"no agent {agent.id!r}")
            fresh = agent_to_row(agent)
            row.name, row.role, row.status, row.data = (
                fresh.name, fresh.role, fresh.status, fresh.data,
            )
            session.add(row)
            session.commit()
        return agent

    def delete(self, agent_id: str) -> None:
        with self._make_session() as session:
            row = session.get(AgentRow, agent_id)
            if row is None:
                raise NotFoundError(f"no agent {agent_id!r}")
            session.delete(row)
            session.commit()


class SqliteWorkflowRepository:
    def __init__(self, make_session: MakeSession) -> None:
        self._make_session = make_session

    def add(self, workflow: Workflow) -> Workflow:
        with self._make_session() as session:
            session.add(workflow_to_row(workflow))
            session.commit()
        return workflow

    def get(self, workflow_id: str) -> Workflow:
        with self._make_session() as session:
            row = session.get(WorkflowRow, workflow_id)
            if row is None:
                raise NotFoundError(f"no workflow {workflow_id!r}")
            return row_to_workflow(row)

    def list(self) -> list[Workflow]:
        with self._make_session() as session:
            return [row_to_workflow(r) for r in session.exec(select(WorkflowRow)).all()]


class SqliteMessageStore:
    def __init__(self, make_session: MakeSession) -> None:
        self._make_session = make_session

    def append(self, message: Message) -> None:
        with self._make_session() as session:
            session.add(message_to_row(message))
            session.commit()

    def history(self, run_id: str) -> list[Message]:
        with self._make_session() as session:
            rows = session.exec(
                select(MessageRow)
                .where(MessageRow.run_id == run_id)
                .order_by(col(MessageRow.seq))
            ).all()
            return [row_to_message(r) for r in rows]


class SqliteRunStore:
    def __init__(self, make_session: MakeSession) -> None:
        self._make_session = make_session

    def save(self, run: RunResult, started_at: str) -> None:
        with self._make_session() as session:
            existing = session.get(RunRow, run.run_id)
            row = existing or RunRow(run_id=run.run_id, workflow_id=run.workflow_id)
            row.workflow_id = run.workflow_id
            row.status = run.status.value
            row.terminal = run.terminal
            row.loop_count = run.loop_count
            row.steps = run.steps
            row.total_tokens = run.total_tokens
            row.total_cost = run.total_cost
            row.error = run.error
            row.started_at = started_at
            session.add(row)
            session.commit()

    def mark_running(self, run_id: str, workflow_id: str, started_at: str) -> None:
        with self._make_session() as session:
            row = session.get(RunRow, run_id) or RunRow(
                run_id=run_id, workflow_id=workflow_id
            )
            row.workflow_id = workflow_id
            row.status = "running"
            row.started_at = started_at
            session.add(row)
            session.commit()

    def get(self, run_id: str) -> RunSummary | None:
        with self._make_session() as session:
            row = session.get(RunRow, run_id)
            return RunSummary.model_validate(row.model_dump()) if row else None

    def list(self) -> list[RunSummary]:
        with self._make_session() as session:
            rows = session.exec(select(RunRow)).all()
            return [RunSummary.model_validate(r.model_dump()) for r in rows]
