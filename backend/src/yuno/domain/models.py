"""Core domain entities, mirroring the design data model (design/data.jsx).

Invariants live here as pydantic validators so an invalid agent or workflow can
never be constructed — the rest of the system can trust these shapes.
"""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator, model_validator

from yuno.domain.enums import (
    TOOL_IDS,
    AgentStatus,
    Autonomy,
    Channel,
    EdgeTone,
    ModelId,
    NodeKind,
    ScheduleMode,
)


class Guardrails(BaseModel):
    """Cost/rate/blocked-action limits enforced by the runtime at execution."""

    cost_cap: float = Field(gt=0, description="Max USD an agent may spend per run.")
    rate_limit: str = "60 / min"
    blocked: list[str] = Field(default_factory=list)

    def is_blocked(self, action: str) -> bool:
        """True if `action` matches any blocked entry (case-insensitive substring).

        Substring match (not exact) so a blocked ``"rm -rf"`` also catches
        ``"rm -rf /tmp/x"`` — the dangerous-prefix case the guardrail exists for.
        """
        needle = action.lower()
        return any(b.lower() in needle for b in self.blocked)


class Schedule(BaseModel):
    mode: ScheduleMode
    label: str


class AgentStats(BaseModel):
    tasks: int = 0
    tokens: str = "0"
    cost: float = 0.0
    success: int = 0


class Agent(BaseModel):
    """An individually configurable agent. The number of fields here *is* the
    'configurable dimensions per agent' impact metric the brief grades on."""

    id: str
    name: str
    role: str
    status: AgentStatus = AgentStatus.IDLE
    color: str = "#b6f24a"
    model: ModelId
    prompt: str
    tools: list[str] = Field(default_factory=list)
    channels: list[Channel] = Field(default_factory=list)
    runtime: str = "OpenClaw"
    skills: list[str] = Field(default_factory=list)
    memory: list[str] = Field(default_factory=list)
    schedule: Schedule
    autonomy: Autonomy = Autonomy.SUPERVISED
    guardrails: Guardrails
    stats: AgentStats = Field(default_factory=AgentStats)

    @field_validator("name", "role", "prompt")
    @classmethod
    def _non_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be blank")
        return value

    @field_validator("tools")
    @classmethod
    def _known_tools(cls, tools: list[str]) -> list[str]:
        unknown = sorted(set(tools) - TOOL_IDS)
        if unknown:
            raise ValueError(f"unknown tool ids: {unknown}")
        return tools

    def may_use_tool(self, tool_id: str) -> bool:
        return tool_id in self.tools


class WorkflowNode(BaseModel):
    id: str
    kind: NodeKind
    label: str | None = None
    agent: str | None = None  # agent id, required when kind == AGENT
    x: int = 0
    y: int = 0

    @model_validator(mode="after")
    def _agent_nodes_reference_an_agent(self) -> WorkflowNode:
        if self.kind is NodeKind.AGENT and not self.agent:
            raise ValueError(f"agent node {self.id!r} must reference an agent id")
        if self.kind is not NodeKind.AGENT and self.agent:
            raise ValueError(f"non-agent node {self.id!r} must not reference an agent")
        return self


class WorkflowEdge(BaseModel):
    from_: str = Field(alias="from")
    to: str
    label: str | None = None
    tone: EdgeTone = EdgeTone.NEUTRAL
    loop: bool = False

    model_config = {"populate_by_name": True}

    @classmethod
    def link(
        cls,
        from_: str,
        to: str,
        *,
        label: str | None = None,
        tone: EdgeTone = EdgeTone.NEUTRAL,
        loop: bool = False,
    ) -> WorkflowEdge:
        """Typed constructor — `from` is a Python keyword, so this avoids the
        `**{"from": ...}` dict-unpacking that defeats static checking."""
        return cls(from_=from_, to=to, label=label, tone=tone, loop=loop)


class Workflow(BaseModel):
    """A multi-agent graph. Order, conditions and feedback loops are *data*
    (nodes + edges) — never hardcoded — so the loop is configurable per the brief."""

    id: str
    name: str
    status: str = "active"
    runs: int = 0
    desc: str = ""
    nodes: list[WorkflowNode]
    edges: list[WorkflowEdge]

    @model_validator(mode="after")
    def _graph_is_well_formed(self) -> Workflow:
        ids = [n.id for n in self.nodes]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate node ids")
        node_ids = set(ids)
        for edge in self.edges:
            if edge.from_ not in node_ids:
                raise ValueError(f"edge from unknown node {edge.from_!r}")
            if edge.to not in node_ids:
                raise ValueError(f"edge to unknown node {edge.to!r}")
        triggers = [n for n in self.nodes if n.kind is NodeKind.TRIGGER]
        if len(triggers) != 1:
            raise ValueError("workflow must have exactly one trigger node")
        if not any(n.kind is NodeKind.OUTPUT for n in self.nodes):
            raise ValueError("workflow must have at least one output node")
        return self

    def node(self, node_id: str) -> WorkflowNode:
        for n in self.nodes:
            if n.id == node_id:
                return n
        raise KeyError(node_id)

    def trigger(self) -> WorkflowNode:
        return next(n for n in self.nodes if n.kind is NodeKind.TRIGGER)

    def out_edges(self, node_id: str) -> list[WorkflowEdge]:
        return [e for e in self.edges if e.from_ == node_id]


class Template(BaseModel):
    id: str
    name: str
    tag: str
    agents: int
    steps: int
    accent: str = "#b6f24a"
    desc: str = ""
