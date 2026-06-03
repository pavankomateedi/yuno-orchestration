"""Agent CRUD endpoints. Request/response bodies are the domain Agent model."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status

from yuno.api.container import Container
from yuno.api.deps import get_container
from yuno.domain.models import Agent

router = APIRouter(prefix="/agents", tags=["agents"])


@router.get("")
def list_agents(container: Container = Depends(get_container)) -> list[Agent]:
    return container.agent_service.list()


@router.post("", status_code=status.HTTP_201_CREATED)
def create_agent(agent: Agent, container: Container = Depends(get_container)) -> Agent:
    return container.agent_service.create(agent)


@router.get("/{agent_id}")
def get_agent(agent_id: str, container: Container = Depends(get_container)) -> Agent:
    return container.agent_service.get(agent_id)


@router.put("/{agent_id}")
def update_agent(
    agent_id: str, agent: Agent, container: Container = Depends(get_container)
) -> Agent:
    # Path id is authoritative; ignore any mismatch in the body.
    return container.agent_service.update(agent.model_copy(update={"id": agent_id}))


@router.delete("/{agent_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_agent(agent_id: str, container: Container = Depends(get_container)) -> None:
    container.agent_service.delete(agent_id)
