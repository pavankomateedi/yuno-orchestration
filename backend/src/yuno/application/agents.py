"""Agent CRUD use cases. Thin orchestration over the repository; entity
invariants are enforced in the domain model, so this layer stays about
coordination, not validation."""

from __future__ import annotations

from yuno.application.ports import AgentRepository
from yuno.domain.models import Agent


class AgentService:
    def __init__(self, repository: AgentRepository) -> None:
        self._repo = repository

    def create(self, agent: Agent) -> Agent:
        return self._repo.add(agent)

    def get(self, agent_id: str) -> Agent:
        return self._repo.get(agent_id)

    def list(self) -> list[Agent]:
        return self._repo.list()

    def update(self, agent: Agent) -> Agent:
        return self._repo.update(agent)

    def delete(self, agent_id: str) -> None:
        """Destroy an agent. In production this also tears down its schedules and
        channel webhooks; here it removes the config record."""
        self._repo.delete(agent_id)
