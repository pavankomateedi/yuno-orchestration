"""Composition root — assembles concrete adapters into application services.

The one place that knows about both the framework/infra and the use cases. Routes
receive a built `Container`; nothing else imports infrastructure directly.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import Engine

from yuno.api.settings import Settings
from yuno.application.agents import AgentService
from yuno.application.channels import ChannelService
from yuno.application.ports import (
    AgentRepository,
    ChannelGateway,
    MessageStore,
    Runtime,
    WorkflowRepository,
)
from yuno.application.runs import Engine as RunEngine
from yuno.application.runs import RunService, RunStore
from yuno.application.workflow_engine import WorkflowEngine
from yuno.domain.enums import Channel
from yuno.domain.models import Template
from yuno.eval.seeds import SEED_AGENTS, SEED_TEMPLATES, SEED_WORKFLOWS
from yuno.infrastructure.clock import SystemClock
from yuno.infrastructure.composite_gateway import CompositeChannelGateway
from yuno.infrastructure.demo_runtime import DemoRuntime
from yuno.infrastructure.realtime import FeedBroadcaster
from yuno.infrastructure.slack import NullChannelGateway, SlackGateway
from yuno.infrastructure.sqlite.db import create_db_engine, init_db, session_factory
from yuno.infrastructure.sqlite.repositories import (
    SqliteAgentRepository,
    SqliteMessageStore,
    SqliteRunStore,
    SqliteWorkflowRepository,
)


@dataclass
class Container:
    settings: Settings
    engine: Engine
    agents: AgentRepository
    workflows: WorkflowRepository
    store: MessageStore
    runs: RunStore
    agent_service: AgentService
    run_service: RunService
    channel_service: ChannelService
    broadcaster: FeedBroadcaster
    templates: list[Template]

    def agent_for_channel(self, channel: Channel) -> str | None:
        """Which agent is bound to `channel` (first match). The brief: 'the UI
        should show which channel each agent is connected to'."""
        for agent in self.agents.list():
            if channel in agent.channels:
                return agent.id
        return None


def _build_runtime(settings: Settings) -> Runtime:
    if settings.runtime == "anthropic":
        # The real runtime: Claude API + sandboxed tool loop. Key comes from
        # ANTHROPIC_API_KEY in the environment (Secrets Manager on AWS).
        from yuno.infrastructure.anthropic_runtime import AnthropicRuntime

        return AnthropicRuntime(workspace_root=Path(settings.openclaw_workspace))
    if settings.runtime == "openclaw":
        from yuno.infrastructure.openclaw import OpenClawRuntime

        return OpenClawRuntime(Path(settings.openclaw_workspace))
    return DemoRuntime()


def _build_checkpointer(settings: Settings) -> Any | None:
    """One durable checkpointer shared by every LangGraph engine instance, so a
    run started by one request can be resumed by a later one.

    Postgres (RDS) when a Postgres URL is configured — survives restarts and is
    shared across tasks; otherwise an in-process InMemorySaver (single-process
    durability, enough for local/dev resume). Returns None for the custom engine.
    """
    if settings.engine != "langgraph":
        return None
    url = settings.db_connection
    if url.startswith("postgresql"):
        from langgraph.checkpoint.postgres import PostgresSaver
        from psycopg.rows import dict_row
        from psycopg_pool import ConnectionPool

        # PostgresSaver requires autocommit + dict_row (see langgraph docs); the
        # SQLAlchemy "+psycopg" driver tag isn't valid libpq, so strip it.
        conninfo = url.replace("postgresql+psycopg://", "postgresql://", 1)
        # Any: the pool's connection row-type generic (dict_row) isn't expressible
        # to mypy through the kwargs dict; PostgresSaver requires dict_row at runtime.
        pool: Any = ConnectionPool(
            conninfo=conninfo, max_size=10, open=True,
            kwargs={"autocommit": True, "row_factory": dict_row},
        )
        saver = PostgresSaver(pool)
        saver.setup()  # idempotent: creates checkpoint tables on first run
        return saver

    from langgraph.checkpoint.memory import InMemorySaver

    return InMemorySaver()


def _build_channel_gateway(settings: Settings) -> ChannelGateway:
    """Compose per-channel gateways for whatever is configured. Unconfigured
    channels fall back to the Null sink inside CompositeChannelGateway."""
    by_channel: dict[Channel, ChannelGateway] = {}
    if settings.slack_enabled:
        from yuno.infrastructure.slack.socket_mode import build_slack_client

        by_channel[Channel.SLACK] = SlackGateway(build_slack_client(settings.slack_bot_token))
    if settings.whatsapp_enabled:
        from yuno.infrastructure.whatsapp import WhatsAppGateway
        from yuno.infrastructure.whatsapp.gateway import HttpxSender

        by_channel[Channel.WHATSAPP] = WhatsAppGateway(
            HttpxSender(settings.wa_phone_number_id, settings.wa_access_token)
        )
    if not by_channel:
        return NullChannelGateway()
    return CompositeChannelGateway(by_channel)


def _seed(agents: AgentRepository, workflows: WorkflowRepository) -> None:
    for agent in SEED_AGENTS:
        agents.add(agent)
    for workflow in SEED_WORKFLOWS:
        workflows.add(workflow)


def build_container(settings: Settings | None = None) -> Container:
    settings = settings or Settings.from_env()
    engine = create_db_engine(settings.db_connection)
    init_db(engine)
    make_session = session_factory(engine)

    agents = SqliteAgentRepository(make_session)
    workflows = SqliteWorkflowRepository(make_session)
    store = SqliteMessageStore(make_session)
    runs = SqliteRunStore(make_session)

    if settings.seed and not agents.list():
        _seed(agents, workflows)

    runtime = _build_runtime(settings)
    clock = SystemClock()
    broadcaster = FeedBroadcaster()
    checkpointer = _build_checkpointer(settings)  # shared across engine instances

    def engine_factory() -> RunEngine:
        if settings.engine == "langgraph":
            from yuno.application.langgraph_engine import LangGraphEngine

            return LangGraphEngine(
                runtime=runtime, agents=agents, store=store, clock=clock,
                feed=broadcaster, checkpointer=checkpointer,
            )
        return WorkflowEngine(
            runtime=runtime, agents=agents, store=store, clock=clock, feed=broadcaster,
        )

    run_service = RunService(
        workflows=workflows, agents=agents, store=store, runs=runs,
        runtime=runtime, clock=clock, feed=broadcaster, engine_factory=engine_factory,
    )
    channel_service = ChannelService(
        runtime=runtime, gateway=_build_channel_gateway(settings), store=store,
        clock=clock, feed=broadcaster,
    )

    return Container(
        settings=settings, engine=engine, agents=agents, workflows=workflows,
        store=store, runs=runs, agent_service=AgentService(agents),
        run_service=run_service, channel_service=channel_service,
        broadcaster=broadcaster, templates=SEED_TEMPLATES,
    )
