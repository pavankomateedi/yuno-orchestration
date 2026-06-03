"""Agent CRUD — the create/edit/delete critical path the brief grades."""

from __future__ import annotations

import pytest
from tests.conftest import make_agent

from yuno.application.agents import AgentService
from yuno.domain.errors import NotFoundError
from yuno.infrastructure.fakes import InMemoryAgentRepository


def service(*agents: object) -> AgentService:
    return AgentService(InMemoryAgentRepository(list(agents)))  # type: ignore[arg-type]


def test_create_then_get_round_trips() -> None:
    svc = service()
    created = svc.create(make_agent(id="echo", name="Echo"))
    assert svc.get("echo") == created


def test_list_returns_all_created() -> None:
    svc = service(make_agent(id="a"), make_agent(id="b"))
    assert {a.id for a in svc.list()} == {"a", "b"}


def test_update_persists_changes() -> None:
    svc = service(make_agent(id="a", role="Coder"))
    svc.update(make_agent(id="a", role="Reviewer"))
    assert svc.get("a").role == "Reviewer"


def test_delete_removes_agent() -> None:
    svc = service(make_agent(id="a"))
    svc.delete("a")
    with pytest.raises(NotFoundError):
        svc.get("a")


@pytest.mark.parametrize("op", ["get", "update", "delete"])
def test_operations_on_missing_agent_raise_not_found(op: str) -> None:
    svc = service()
    with pytest.raises(NotFoundError):
        if op == "get":
            svc.get("ghost")
        elif op == "update":
            svc.update(make_agent(id="ghost"))
        else:
            svc.delete("ghost")
