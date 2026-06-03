"""SQLite adapters honor the same port contracts the fakes do, including the
round-trip of rich nested config and the ordered message trail."""

from __future__ import annotations

import pytest
from tests.conftest import make_agent

from yuno.application.workflow_engine import RunStatus, WorkflowEngine
from yuno.domain.errors import NotFoundError
from yuno.domain.messaging import Message
from yuno.eval.seeds import DEV_WORKFLOW, SEED_AGENTS
from yuno.infrastructure.fakes import FrozenClock, ScriptedRuntime
from yuno.infrastructure.sqlite.db import create_db_engine, init_db, session_factory
from yuno.infrastructure.sqlite.repositories import (
    SqliteAgentRepository,
    SqliteMessageStore,
    SqliteRunStore,
    SqliteWorkflowRepository,
)


@pytest.fixture
def make_session():  # type: ignore[no-untyped-def]
    engine = create_db_engine(":memory:")
    init_db(engine)
    return session_factory(engine)


def test_agent_round_trips_with_nested_config(make_session) -> None:  # type: ignore[no-untyped-def]
    repo = SqliteAgentRepository(make_session)
    repo.add(make_agent(id="atlas", tools=["shell", "git"], memory=["uses pnpm"]))
    got = repo.get("atlas")
    assert got.tools == ["shell", "git"]
    assert got.memory == ["uses pnpm"]
    assert got.guardrails.cost_cap == 8.0


def test_update_and_delete(make_session) -> None:  # type: ignore[no-untyped-def]
    repo = SqliteAgentRepository(make_session)
    repo.add(make_agent(id="a", role="Coder"))
    repo.update(make_agent(id="a", role="Reviewer"))
    assert repo.get("a").role == "Reviewer"
    repo.delete("a")
    with pytest.raises(NotFoundError):
        repo.get("a")


def test_missing_agent_raises_not_found(make_session) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(NotFoundError):
        SqliteAgentRepository(make_session).get("ghost")


def test_workflow_graph_round_trips_with_loop_edge(make_session) -> None:  # type: ignore[no-untyped-def]
    repo = SqliteWorkflowRepository(make_session)
    repo.add(DEV_WORKFLOW)
    got = repo.get("dev")
    assert len(got.edges) == 6
    assert any(e.loop for e in got.edges)  # the feedback edge survives persistence


def test_message_store_orders_by_seq(make_session) -> None:  # type: ignore[no-untyped-def]
    store = SqliteMessageStore(make_session)
    store.append(Message(run_id="r1", seq=2, from_="b", to="c", text="second"))
    store.append(Message(run_id="r1", seq=1, from_="a", to="b", text="first"))
    assert [m.text for m in store.history("r1")] == ["first", "second"]


def test_engine_persists_a_full_run_to_sqlite(make_session) -> None:  # type: ignore[no-untyped-def]
    # End-to-end: the real engine against SQLite adapters reproduces the golden
    # Dev run, and the trail is durable.
    from yuno.eval.goldenset import GOLDEN_SET

    scenario = next(s for s in GOLDEN_SET if s.id == "dev_reject_then_approve")
    agents = SqliteAgentRepository(make_session)
    workflows = SqliteWorkflowRepository(make_session)
    store = SqliteMessageStore(make_session)
    for agent in SEED_AGENTS:
        agents.add(agent)
    workflows.add(DEV_WORKFLOW)

    engine = WorkflowEngine(ScriptedRuntime(scenario.scripts), agents, store, clock=FrozenClock())
    run = engine.execute(workflows.get("dev"), scenario.trigger, run_id="r1")

    assert run.status is RunStatus.COMPLETED
    assert run.terminal == "Shipped to staging"
    assert len(store.history("r1")) == 6


def test_run_store_saves_and_lists_summaries(make_session) -> None:  # type: ignore[no-untyped-def]
    from yuno.application.workflow_engine import RunResult

    runs = SqliteRunStore(make_session)
    result = RunResult(run_id="r9", workflow_id="dev", status=RunStatus.COMPLETED,
                       terminal="Shipped to staging", total_cost=0.12)
    runs.save(result, started_at="12:00:00")

    assert runs.get("r9").terminal == "Shipped to staging"
    assert [s.run_id for s in runs.list()] == ["r9"]
