"""LangGraph-backed workflow engine — durable, checkpointed, resumable.

A second engine alongside the custom `WorkflowEngine`, selectable via config. It
compiles the *same* data-model `Workflow` (nodes + edges — still "configurable,
not hardcoded") into a LangGraph `StateGraph`, so the orchestration logic is
data-driven exactly as before. Agent nodes call the same `Runtime` port; routing
reuses the proven `_pick_edge`; guardrails reuse `GuardrailService`; every handoff
is persisted to the same `MessageStore`. The win LangGraph adds: a **checkpointer**
persists run state after each node, so a run that times out or crashes can resume
from its last checkpoint (`invoke(None, config)` with the same `thread_id`).

It exposes the identical `execute(workflow, trigger_text, run_id) -> RunResult`
boundary, so the golden set runs against it unchanged (with an in-memory
checkpointer + the scripted runtime in tests).
"""

from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict

from yuno.application.guardrails import GuardrailService
from yuno.application.ports import (
    AgentRepository,
    AgentRequest,
    Clock,
    FeedSink,
    MessageStore,
    NullClock,
    NullFeedSink,
    Runtime,
)
from yuno.application.workflow_engine import (
    DEFAULT_STEP_BUDGET,
    RunResult,
    RunStatus,
    route_agent_out,
    route_condition_out,
)
from yuno.domain.enums import EdgeTone, NodeKind, Verdict
from yuno.domain.errors import (
    ApprovalRequired,
    DomainError,
    GuardrailViolation,
    WorkflowError,
)
from yuno.domain.messaging import FeedEvent, Message
from yuno.domain.models import Workflow, WorkflowNode

_END = "__end__"  # our sentinel; mapped to langgraph END in the graph wiring


class _State(TypedDict, total=False):
    """Mirror of the custom engine's _RunContext, as LangGraph graph state.

    `trail`/`feed` accumulate via an add-reducer; everything else is last-write.
    Nodes run sequentially in our graphs, so reading-then-incrementing `seq`/
    counters is safe.
    """

    pending_from: str
    pending_text: str
    pending_tone: str
    pending_loop: bool
    pending_tokens: int
    pending_cost: float
    seq: int
    loop_count: int
    total_tokens: int
    total_cost: float
    cost_by_agent: dict[str, float]
    trail: Annotated[list[Message], operator.add]
    feed: Annotated[list[FeedEvent], operator.add]
    last_verdict: str | None
    last_route: str | None
    terminal: str | None
    status: str
    error: str | None
    halted_at: str | None
    next: str
    run_id: str


class LangGraphEngine:
    def __init__(
        self,
        runtime: Runtime,
        agents: AgentRepository,
        store: MessageStore,
        clock: Clock | None = None,
        feed: FeedSink | None = None,
        step_budget: int = DEFAULT_STEP_BUDGET,
        checkpointer: Any | None = None,
    ) -> None:
        self._runtime = runtime
        self._agents = agents
        self._store = store
        self._clock = clock or NullClock()
        self._feed = feed or NullFeedSink()
        self._guardrails = GuardrailService()
        self._step_budget = step_budget
        # Default to an in-memory checkpointer so the engine is durable-by-default
        # in tests; production injects a PostgresSaver.
        if checkpointer is None:
            from langgraph.checkpoint.memory import InMemorySaver

            checkpointer = InMemorySaver()
        self._checkpointer = checkpointer

    # ── public API (matches WorkflowEngine.execute) ──────────────────────────
    def execute(self, workflow: Workflow, trigger_text: str, run_id: str) -> RunResult:
        graph = self._compile(workflow)
        config = {
            "configurable": {"thread_id": run_id},
            "recursion_limit": self._step_budget,
        }
        trigger = workflow.trigger()
        initial: _State = {
            "run_id": run_id,
            "pending_from": trigger.id, "pending_text": trigger_text,
            "pending_tone": EdgeTone.NEUTRAL.value, "pending_loop": False,
            "pending_tokens": 0, "pending_cost": 0.0, "seq": 0, "loop_count": 0,
            "total_tokens": 0, "total_cost": 0.0, "cost_by_agent": {},
            "trail": [], "feed": [], "last_verdict": None, "last_route": None,
            "terminal": None, "status": "", "error": None, "halted_at": None,
        }
        return self._run(graph, initial, config, workflow.id, run_id)

    def resume(self, workflow: Workflow, run_id: str) -> RunResult:
        """Continue a checkpointed run from where it stopped (timeout/crash)."""
        graph = self._compile(workflow)
        config = {
            "configurable": {"thread_id": run_id},
            "recursion_limit": self._step_budget,
        }
        return self._run(graph, None, config, workflow.id, run_id)

    # ── execution + result assembly ──────────────────────────────────────────
    def _run(
        self, graph: Any, inputs: _State | None, config: dict[str, Any],
        workflow_id: str, run_id: str,
    ) -> RunResult:
        from langgraph.errors import GraphRecursionError

        try:
            final: dict[str, Any] = graph.invoke(inputs, config)
        except GraphRecursionError:
            return RunResult(
                run_id=run_id, workflow_id=workflow_id, status=RunStatus.FAILED,
                error="feedback loop did not converge within the step budget",
                halted_at=None,
            )
        status_str = final.get("status") or RunStatus.COMPLETED.value
        status = RunStatus(status_str)
        return RunResult(
            run_id=run_id, workflow_id=workflow_id, status=status,
            terminal=final.get("terminal") if status is RunStatus.COMPLETED else None,
            loop_count=final.get("loop_count", 0), steps=len(final.get("trail", [])),
            total_tokens=final.get("total_tokens", 0),
            total_cost=round(final.get("total_cost", 0.0), 6),
            trail=final.get("trail", []), feed=final.get("feed", []),
            error=final.get("error"), halted_at=final.get("halted_at"),
        )

    # ── graph construction ───────────────────────────────────────────────────
    def _compile(self, workflow: Workflow) -> Any:
        from langgraph.graph import END, START, StateGraph

        builder: Any = StateGraph(_State)
        for node in workflow.nodes:
            builder.add_node(node.id, self._make_node(workflow, node))

        builder.add_edge(START, workflow.trigger().id)
        path_map = {n.id: n.id for n in workflow.nodes}
        path_map[_END] = END
        for node in workflow.nodes:
            if node.kind is NodeKind.OUTPUT:
                builder.add_edge(node.id, END)
            else:
                builder.add_conditional_edges(node.id, _next_node, path_map)
        return builder.compile(checkpointer=self._checkpointer)

    def _make_node(self, workflow: Workflow, node: WorkflowNode):  # type: ignore[no-untyped-def]
        if node.kind is NodeKind.TRIGGER:
            return lambda state: self._trigger_node(workflow, node, state)
        if node.kind is NodeKind.OUTPUT:
            return lambda state: self._output_node(node, state)
        if node.kind is NodeKind.CONDITION:
            return lambda state: self._condition_node(workflow, node, state)
        return lambda state: self._agent_node(workflow, node, state)

    # ── node implementations (mirror WorkflowEngine semantics) ───────────────
    def _trigger_node(self, workflow: Workflow, node: WorkflowNode, state: _State) -> _State:
        edges = workflow.out_edges(node.id)
        if len(edges) != 1:
            return _halt(RunStatus.FAILED, f"node {node.id!r} must have exactly one out-edge")
        edge = edges[0]
        return {"pending_tone": edge.tone.value, "next": edge.to}

    def _agent_node(self, workflow: Workflow, node: WorkflowNode, state: _State) -> _State:
        try:
            agent = self._agents.get(node.agent or "")
        except DomainError as exc:
            return _halt(RunStatus.FAILED, str(exc), node.id)
        delta = self._persist_handoff(agent.id, state)

        try:
            result = self._runtime.run_agent(
                AgentRequest(agent=agent, inbox=state["pending_text"], run_id=_thread(state)),
            )
        except ApprovalRequired as exc:
            return {**delta, **_halt(RunStatus.NEEDS_APPROVAL, str(exc), agent.id)}
        except GuardrailViolation as exc:
            return {**delta, **_halt(RunStatus.BLOCKED, str(exc), agent.id)}
        except WorkflowError as exc:
            return {**delta, **_halt(RunStatus.FAILED, str(exc), agent.id)}

        # The turn ran and incurred spend — record it BEFORE any halt so a
        # blocked/approval/routing halt still reports the cost (parity with the
        # custom engine).
        by_agent = dict(state.get("cost_by_agent", {}))
        by_agent[agent.id] = by_agent.get(agent.id, 0.0) + result.cost
        spend: _State = {
            "cost_by_agent": by_agent,
            "total_tokens": state.get("total_tokens", 0) + result.tokens,
            "total_cost": state.get("total_cost", 0.0) + result.cost,
        }

        try:
            self._guardrails.check_tool_calls(agent, result.tool_calls)
            self._guardrails.check_cost(agent, by_agent[agent.id])
            self._guardrails.check_approval(agent, result)
        except ApprovalRequired as exc:
            return {**delta, **spend, **_halt(RunStatus.NEEDS_APPROVAL, str(exc), agent.id)}
        except GuardrailViolation as exc:
            return {**delta, **spend, **_halt(RunStatus.BLOCKED, str(exc), agent.id)}

        tool_feed: list[FeedEvent] = []
        for call in result.tool_calls:
            tool_feed.append(FeedEvent(
                t=self._clock.timestamp(), kind="tool", agent=agent.id,
                text=f"{call.tool} → {call.detail}", tokens=call.tokens, cost=call.cost,
            ))

        try:
            edge = route_agent_out(
                workflow.out_edges(node.id), result.route, result.verdict, node.id,
            )
        except WorkflowError as exc:
            return {**delta, **spend, **_halt(RunStatus.FAILED, str(exc), agent.id)}

        return {
            **delta,
            **spend,
            "feed": delta.get("feed", []) + tool_feed,
            "last_verdict": result.verdict.value if result.verdict else None,
            "last_route": result.route,
            "pending_from": agent.id, "pending_text": result.output,
            "pending_tone": edge.tone.value, "pending_loop": edge.loop,
            "pending_tokens": result.tokens, "pending_cost": result.cost,
            "loop_count": state.get("loop_count", 0) + (1 if edge.loop else 0),
            "next": edge.to,
        }

    def _condition_node(self, workflow: Workflow, node: WorkflowNode, state: _State) -> _State:
        raw_verdict = state.get("last_verdict")
        verdict = Verdict(raw_verdict) if raw_verdict else None
        try:
            edge = route_condition_out(
                workflow.out_edges(node.id), state.get("last_route"), verdict, node.id,
            )
        except ApprovalRequired as exc:
            # Undecided decision gate → pause for a human, don't auto-pick a branch.
            return _halt(RunStatus.NEEDS_APPROVAL, str(exc), node.id)
        return {
            "pending_tone": edge.tone.value, "pending_loop": edge.loop,
            "loop_count": state.get("loop_count", 0) + (1 if edge.loop else 0),
            "next": edge.to,
        }

    def _output_node(self, node: WorkflowNode, state: _State) -> _State:
        delta = self._persist_handoff(node.id, state)
        return {**delta, "terminal": node.label, "status": RunStatus.COMPLETED.value,
                "next": _END}

    # ── shared persistence (mirrors _persist_handoff) ────────────────────────
    def _persist_handoff(self, to_id: str, state: _State) -> _State:
        seq = state.get("seq", 0) + 1
        message = Message(
            run_id=_thread(state), seq=seq, from_=state["pending_from"], to=to_id,
            text=state["pending_text"], tone=EdgeTone(state["pending_tone"]),
            loop=state.get("pending_loop", False),
            tokens=state.get("pending_tokens", 0), cost=state.get("pending_cost", 0.0),
        )
        self._store.append(message)
        event = FeedEvent(
            t=self._clock.timestamp(), kind="msg", from_=message.from_, to=message.to,
            text=message.text, tone=message.tone, tokens=message.tokens, cost=message.cost,
        )
        self._feed.emit(event)
        return {"seq": seq, "trail": [message], "feed": [event]}


def _next_node(state: _State) -> str:
    return state.get("next", _END)


def _halt(status: RunStatus, error: str, halted_at: str | None = None) -> _State:
    return {"status": status.value, "error": error, "halted_at": halted_at, "next": _END}


def _thread(state: _State) -> str:
    """The run_id (== langgraph thread_id), carried in state for Message.run_id."""
    return state.get("run_id", "") or ""
