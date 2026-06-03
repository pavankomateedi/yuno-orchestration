"""The workflow graph executor.

Walks a workflow's nodes/edges, dispatching agent turns to the Runtime, routing
through condition nodes, and following feedback (loop) edges back upstream. Order,
conditions and loops are all read from data — nothing about any specific workflow
is hardcoded here. Every handoff is persisted; every turn is guardrail-checked.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field

from yuno.application.guardrails import GuardrailService
from yuno.application.ports import (
    AgentRepository,
    AgentRequest,
    AgentResult,
    Clock,
    FeedSink,
    MessageStore,
    NullClock,
    NullFeedSink,
    Runtime,
)
from yuno.domain.enums import EdgeTone, NodeKind, Verdict
from yuno.domain.errors import (
    AmbiguousRouteError,
    ApprovalRequired,
    GuardrailViolation,
    LoopLimitExceeded,
    WorkflowError,
)
from yuno.domain.messaging import FeedEvent, Message
from yuno.domain.models import Workflow, WorkflowEdge, WorkflowNode

DEFAULT_STEP_BUDGET = 50


class RunStatus(StrEnum):
    RUNNING = "running"            # async run accepted, executing in the background
    COMPLETED = "completed"
    NEEDS_APPROVAL = "needs_approval"
    BLOCKED = "blocked"
    FAILED = "failed"


class RunResult(BaseModel):
    run_id: str
    workflow_id: str
    status: RunStatus
    terminal: str | None = None       # label of the output node reached
    loop_count: int = 0               # how many times a feedback edge was taken
    steps: int = 0
    total_tokens: int = 0
    total_cost: float = 0.0
    trail: list[Message] = Field(default_factory=list)
    feed: list[FeedEvent] = Field(default_factory=list)
    error: str | None = None
    halted_at: str | None = None      # node id where a guardrail stopped the run


class WorkflowEngine:
    def __init__(
        self,
        runtime: Runtime,
        agents: AgentRepository,
        store: MessageStore,
        clock: Clock | None = None,
        feed: FeedSink | None = None,
        step_budget: int = DEFAULT_STEP_BUDGET,
    ) -> None:
        self._runtime = runtime
        self._agents = agents
        self._store = store
        self._clock = clock or NullClock()
        self._feed = feed or NullFeedSink()
        self._guardrails = GuardrailService()
        self._step_budget = step_budget

    def execute(self, workflow: Workflow, trigger_text: str, run_id: str) -> RunResult:
        ctx = _RunContext(workflow=workflow, run_id=run_id)
        trigger = workflow.trigger()
        ctx.pending_from = trigger.id
        ctx.pending_text = trigger_text
        node: WorkflowNode | None = trigger

        try:
            while node is not None:
                if ctx.steps >= self._step_budget:
                    raise LoopLimitExceeded(
                        f"workflow {workflow.id!r} exceeded {self._step_budget} steps "
                        "without reaching an output (feedback loop did not converge)"
                    )
                ctx.steps += 1
                node = self._advance(node, ctx)
        except ApprovalRequired as exc:
            return ctx.finish(RunStatus.NEEDS_APPROVAL, error=str(exc))
        except GuardrailViolation as exc:
            return ctx.finish(RunStatus.BLOCKED, error=str(exc))
        except WorkflowError as exc:
            return ctx.finish(RunStatus.FAILED, error=str(exc))

        return ctx.finish(RunStatus.COMPLETED, terminal=ctx.terminal)

    def _advance(self, node: WorkflowNode, ctx: _RunContext) -> WorkflowNode | None:
        if node.kind is NodeKind.TRIGGER:
            edge = self._single_out_edge(ctx.workflow, node)
            ctx.pending_tone = edge.tone
            return ctx.workflow.node(edge.to)

        if node.kind is NodeKind.OUTPUT:
            self._persist_handoff(node.id, ctx)  # terminal record of the trail
            ctx.terminal = node.label
            return None

        if node.kind is NodeKind.CONDITION:
            ctx.active_node = node.id  # so an undecided gate halts AT the condition
            edge = self._route_condition(ctx.workflow, node, ctx.last_result)
            ctx.apply_route(edge)
            return ctx.workflow.node(edge.to)

        return self._run_agent_node(node, ctx)

    def _run_agent_node(self, node: WorkflowNode, ctx: _RunContext) -> WorkflowNode:
        agent = self._agents.get(node.agent or "")
        self._persist_handoff(agent.id, ctx)  # inbound handoff into this agent

        # From here on, this agent is the one acting — so if a guardrail halts the
        # run mid-turn, `halted_at` should name this agent, not the upstream sender.
        ctx.active_node = agent.id

        result = self._runtime.run_agent(
            AgentRequest(agent=agent, inbox=ctx.pending_text, run_id=ctx.run_id)
        )

        # Guardrails before the turn's effects are accepted.
        self._guardrails.check_tool_calls(agent, result.tool_calls)
        ctx.spend(agent.id, result)
        self._guardrails.check_cost(agent, ctx.cost_by_agent[agent.id])
        self._guardrails.check_approval(agent, result)

        for call in result.tool_calls:
            self._emit(
                ctx,
                FeedEvent(
                    t=self._clock.timestamp(), kind="tool", agent=agent.id,
                    text=f"{call.tool} → {call.detail}", tokens=call.tokens, cost=call.cost,
                ),
            )

        ctx.last_result = result
        edge = self._route_agent(ctx.workflow, node, result)
        ctx.carry_output(agent.id, result, edge)
        return ctx.workflow.node(edge.to)

    def _persist_handoff(self, to_id: str, ctx: _RunContext) -> None:
        ctx.seq += 1
        message = Message(
            run_id=ctx.run_id, seq=ctx.seq, from_=ctx.pending_from, to=to_id,
            text=ctx.pending_text, tone=ctx.pending_tone, loop=ctx.pending_loop,
            tokens=ctx.pending_tokens, cost=ctx.pending_cost,
        )
        self._store.append(message)
        ctx.trail.append(message)
        self._emit(
            ctx,
            FeedEvent(
                t=self._clock.timestamp(), kind="msg", from_=message.from_, to=message.to,
                text=message.text, tone=message.tone, tokens=message.tokens, cost=message.cost,
            ),
        )

    def _emit(self, ctx: _RunContext, event: FeedEvent) -> None:
        ctx.feed.append(event)
        self._feed.emit(event)

    @staticmethod
    def _single_out_edge(workflow: Workflow, node: WorkflowNode) -> WorkflowEdge:
        edges = workflow.out_edges(node.id)
        if len(edges) != 1:
            raise WorkflowError(f"node {node.id!r} must have exactly one out-edge")
        return edges[0]

    @staticmethod
    def _route_agent(
        workflow: Workflow, node: WorkflowNode, result: AgentResult
    ) -> WorkflowEdge:
        return route_agent_out(
            workflow.out_edges(node.id), result.route, result.verdict, node.id
        )

    @staticmethod
    def _route_condition(
        workflow: Workflow, node: WorkflowNode, last: AgentResult | None
    ) -> WorkflowEdge:
        if last is None:
            raise WorkflowError(f"condition {node.id!r} has no preceding agent result")
        # Conditions fall back to the happy-path edge when no verdict/route is
        # present (a real model won't always emit one) — recorded via edge tone.
        return route_condition_out(
            workflow.out_edges(node.id), last.route, last.verdict, node.id
        )


def _pick_edge(
    edges: list[WorkflowEdge],
    route: str | None,
    verdict: Verdict | None,
    node_id: str,
) -> WorkflowEdge | None:
    """Choose among multiple out-edges: by explicit route label first, then by the
    verdict→tone convention (approved=ok, rejected=bad). Returns None when nothing
    matched, so callers decide how an undecided branch is handled."""
    if route is not None:
        for edge in edges:
            if route in (edge.label, edge.to):
                return edge
    if verdict is not None:
        want = EdgeTone.OK if verdict is Verdict.APPROVED else EdgeTone.BAD
        for edge in edges:
            if edge.tone is want:
                return edge
    return None


def route_agent_out(
    edges: list[WorkflowEdge], route: str | None, verdict: Verdict | None, node_id: str
) -> WorkflowEdge:
    """Pick an agent node's out-edge: single edge passes through; multiple need a
    route/verdict. Shared by both engines so routing rules can't drift."""
    if not edges:
        raise WorkflowError(f"agent node {node_id!r} has no out-edge")
    if len(edges) == 1:
        return edges[0]
    edge = _pick_edge(edges, route, verdict, node_id)
    if edge is None:
        raise AmbiguousRouteError(
            f"node {node_id!r} has {len(edges)} out-edges and no route/verdict selected one"
        )
    return edge


def route_condition_out(
    edges: list[WorkflowEdge], route: str | None, verdict: Verdict | None, node_id: str
) -> WorkflowEdge:
    """Pick a condition node's out-edge: single edge passes through; otherwise
    route/verdict. When the upstream agent gave NO verdict/route, a decision gate
    must NOT silently pick a branch — it pauses for human sign-off (the decision
    is too important to default-approve)."""
    if len(edges) == 1:
        return edges[0]
    edge = _pick_edge(edges, route, verdict, node_id)
    if edge is None:
        raise ApprovalRequired(
            f"condition {node_id!r} needs a human decision: the agent gave no "
            "verdict/route to choose an out-edge"
        )
    return edge


class _RunContext:
    """Mutable bookkeeping for a single run. Holds the in-flight handoff
    (`pending_*`) so each edge traversal persists the correct from→to message."""

    def __init__(self, workflow: Workflow, run_id: str) -> None:
        self.workflow = workflow
        self.run_id = run_id
        self.seq = 0
        self.steps = 0
        self.loop_count = 0
        self.total_tokens = 0
        self.total_cost = 0.0
        self.cost_by_agent: dict[str, float] = {}
        self.trail: list[Message] = []
        self.feed: list[FeedEvent] = []
        self.last_result: AgentResult | None = None
        self.terminal: str | None = None
        self.active_node: str | None = None  # the node currently acting (for halted_at)
        # in-flight handoff being routed toward the next node
        self.pending_from = ""
        self.pending_text = ""
        self.pending_tone: EdgeTone = EdgeTone.NEUTRAL
        self.pending_loop = False
        self.pending_tokens = 0
        self.pending_cost = 0.0

    def spend(self, agent_id: str, result: AgentResult) -> None:
        self.cost_by_agent[agent_id] = self.cost_by_agent.get(agent_id, 0.0) + result.cost
        self.total_cost += result.cost
        self.total_tokens += result.tokens

    def carry_output(self, agent_id: str, result: AgentResult, edge: WorkflowEdge) -> None:
        self.pending_from = agent_id
        self.pending_text = result.output
        self.pending_tone = edge.tone
        self.pending_loop = edge.loop
        self.pending_tokens = result.tokens
        self.pending_cost = result.cost
        if edge.loop:
            self.loop_count += 1

    def apply_route(self, edge: WorkflowEdge) -> None:
        """A condition routes the *feeding agent's* message onward; sender/text
        carry through, only tone/loop change."""
        self.pending_tone = edge.tone
        self.pending_loop = edge.loop
        if edge.loop:
            self.loop_count += 1

    def finish(
        self, status: RunStatus, terminal: str | None = None, error: str | None = None
    ) -> RunResult:
        return RunResult(
            run_id=self.run_id, workflow_id=self.workflow.id, status=status,
            # steps = persisted handoffs (engine-independent), not internal advances,
            # so the custom and LangGraph engines report the same value.
            terminal=terminal, loop_count=self.loop_count, steps=len(self.trail),
            total_tokens=self.total_tokens, total_cost=round(self.total_cost, 6),
            trail=self.trail, feed=self.feed, error=error,
            halted_at=(self.active_node if status is not RunStatus.COMPLETED else None),
        )
