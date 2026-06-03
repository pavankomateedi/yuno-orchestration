"""Translate between domain models and ORM rows. Keeping this in one place stops
SQLModel types leaking into the domain or application layers."""

from __future__ import annotations

from yuno.domain.enums import EdgeTone
from yuno.domain.messaging import Message
from yuno.domain.models import Agent, Workflow
from yuno.infrastructure.sqlite.tables import AgentRow, MessageRow, WorkflowRow


def agent_to_row(agent: Agent) -> AgentRow:
    return AgentRow(
        id=agent.id, name=agent.name, role=agent.role, status=agent.status.value,
        data=agent.model_dump(mode="json"),
    )


def row_to_agent(row: AgentRow) -> Agent:
    return Agent.model_validate(row.data)


def workflow_to_row(workflow: Workflow) -> WorkflowRow:
    return WorkflowRow(
        id=workflow.id, name=workflow.name, status=workflow.status,
        data=workflow.model_dump(mode="json", by_alias=True),
    )


def row_to_workflow(row: WorkflowRow) -> Workflow:
    return Workflow.model_validate(row.data)


def message_to_row(message: Message) -> MessageRow:
    return MessageRow(
        run_id=message.run_id, seq=message.seq, from_=message.from_, to=message.to,
        text=message.text, tone=message.tone.value, tokens=message.tokens,
        cost=message.cost, loop=message.loop,
    )


def row_to_message(row: MessageRow) -> Message:
    return Message(
        run_id=row.run_id, seq=row.seq, from_=row.from_, to=row.to, text=row.text,
        tone=EdgeTone(row.tone), tokens=row.tokens, cost=row.cost, loop=row.loop,
    )
