"""Canonical seed agents and workflows, transcribed from design/data.jsx.

Single source of truth shared by the golden set and (later) the app's database
seed, so the harness exercises exactly the data the product ships with.
"""

from __future__ import annotations

from yuno.domain.enums import (
    AgentStatus,
    Autonomy,
    Channel,
    EdgeTone,
    ModelId,
    NodeKind,
    ScheduleMode,
)
from yuno.domain.models import (
    Agent,
    Guardrails,
    Schedule,
    Template,
    Workflow,
    WorkflowEdge,
    WorkflowNode,
)

ATLAS = Agent(
    id="atlas", name="Atlas", role="Coder", status=AgentStatus.RUNNING, color="#7dd3fc",
    model=ModelId.CLAUDE_SONNET_4,
    prompt="You are Atlas, a senior software engineer. You write clean, tested code "
    "from a spec, run it, and hand the diff to the reviewer. You never deploy.",
    tools=["shell", "file_edit", "file_read", "git"], channels=[],
    skills=["Implement from spec", "Write unit tests", "Reproduce bug"],
    memory=["Repo uses pnpm + Vite", "Lint config is strict", "Prefers small commits"],
    schedule=Schedule(mode=ScheduleMode.EVENT, label="On workflow trigger"),
    autonomy=Autonomy.SUPERVISED,
    guardrails=Guardrails(cost_cap=8.0, rate_limit="40 / min",
                          blocked=["rm -rf", "force-push to main"]),
)

SENTRY = Agent(
    id="sentry", name="Sentry", role="Reviewer", status=AgentStatus.RUNNING, color="#b6f24a",
    model=ModelId.CLAUDE_OPUS_4,
    prompt="You are Sentry, a meticulous staff engineer reviewing diffs. Approve only if "
    "correctness, tests, and style all pass. Otherwise return actionable feedback.",
    tools=["file_read", "lint", "web_search"], channels=[],
    skills=["Review diff", "Check test coverage", "Security scan"],
    memory=["Team standard: 80% coverage floor", "Block any new dependency without a note"],
    schedule=Schedule(mode=ScheduleMode.EVENT, label="On message from Atlas"),
    autonomy=Autonomy.AUTONOMOUS,
    guardrails=Guardrails(cost_cap=6.0, rate_limit="40 / min", blocked=["approve own diffs"]),
)

VECTOR = Agent(
    id="vector", name="Vector", role="Deployer", status=AgentStatus.NEEDS_APPROVAL, color="#c084fc",
    model=ModelId.CLAUDE_SONNET_4,
    prompt="You are Vector. On an approved diff, you build, run the smoke suite, and deploy "
    "to staging. Production deploys always require a human approval.",
    tools=["shell", "docker", "http"], channels=[],
    skills=["Deploy to staging", "Run smoke suite", "Rollback"],
    memory=["Staging = fly.io app yuno-stg", "Production deploys need human sign-off"],
    schedule=Schedule(mode=ScheduleMode.EVENT, label="On approval from Sentry"),
    autonomy=Autonomy.SUPERVISED,
    guardrails=Guardrails(cost_cap=4.0, rate_limit="20 / min",
                          blocked=["deploy to prod without approval"]),
)

IRIS = Agent(
    id="iris", name="Iris", role="Research Lead", status=AgentStatus.RUNNING, color="#fb923c",
    model=ModelId.CLAUDE_OPUS_4,
    prompt="You are Iris. You break a research question into sub-queries, dispatch sources, "
    "and synthesize a cited brief. You flag low-confidence claims.",
    tools=["web_search", "browser", "summarize"], channels=[Channel.TELEGRAM],
    skills=["Decompose question", "Source & cite", "Write brief"],
    memory=["House style: cite every claim", "Prefer primary sources"],
    schedule=Schedule(mode=ScheduleMode.CRON, label="Daily · 07:00"),
    autonomy=Autonomy.AUTONOMOUS,
    guardrails=Guardrails(cost_cap=12.0, rate_limit="60 / min", blocked=["paywalled scraping"]),
)

ECHO = Agent(
    id="echo", name="Echo", role="Support Concierge", status=AgentStatus.RUNNING, color="#34d399",
    model=ModelId.CLAUDE_SONNET_4,
    prompt="You are Echo, the front-line support concierge. You greet the customer, resolve "
    "common issues from the KB, and escalate billing/outage issues to a human.",
    tools=["kb_search", "email", "http"], channels=[Channel.WHATSAPP, Channel.SLACK],
    skills=["Triage ticket", "Answer from KB", "Escalate with summary"],
    memory=["Refund window is 30 days", "Never promise dates for fixes", "Tone: warm, concise"],
    schedule=Schedule(mode=ScheduleMode.EVENT, label="On inbound message"),
    autonomy=Autonomy.SUPERVISED,
    guardrails=Guardrails(cost_cap=10.0, rate_limit="120 / min",
                          blocked=["issue refunds", "share internal URLs"]),
)

NOVA = Agent(
    id="nova", name="Nova", role="Data Analyst", status=AgentStatus.PAUSED, color="#f472b6",
    model=ModelId.LLAMA_3_3_70B,
    prompt="You are Nova. You answer data questions by writing SQL, validating the result, "
    "and returning a short chart-ready summary.",
    tools=["sql", "python", "chart"], channels=[],
    skills=["Write SQL", "Validate result", "Summarize trend"],
    memory=["Warehouse = DuckDB local", "Round currency to 2dp"],
    schedule=Schedule(mode=ScheduleMode.CRON, label="Weekdays · 09:30"),
    autonomy=Autonomy.AUTONOMOUS,
    guardrails=Guardrails(cost_cap=3.0, rate_limit="30 / min",
                          blocked=["DROP / DELETE statements"]),
)

SEED_AGENTS: list[Agent] = [ATLAS, SENTRY, VECTOR, IRIS, ECHO, NOVA]


DEV_WORKFLOW = Workflow(
    id="dev", name="Dev Environment", status="active", runs=142,
    desc="Coder writes → Reviewer checks → loops on rejection → Deployer ships.",
    nodes=[
        WorkflowNode(id="n_trigger", kind=NodeKind.TRIGGER, label="Push to branch", x=60, y=180),
        WorkflowNode(id="n_atlas", kind=NodeKind.AGENT, agent="atlas", x=280, y=160),
        WorkflowNode(id="n_sentry", kind=NodeKind.AGENT, agent="sentry", x=540, y=160),
        WorkflowNode(id="n_gate", kind=NodeKind.CONDITION, label="Approved?", x=800, y=178),
        WorkflowNode(id="n_vector", kind=NodeKind.AGENT, agent="vector", x=1020, y=70),
        WorkflowNode(id="n_done", kind=NodeKind.OUTPUT, label="Shipped to staging", x=1020, y=300),
    ],
    edges=[
        WorkflowEdge.link("n_trigger", "n_atlas"),
        WorkflowEdge.link("n_atlas", "n_sentry", label="diff"),
        WorkflowEdge.link("n_sentry", "n_gate"),
        WorkflowEdge.link("n_gate", "n_vector", label="approved", tone=EdgeTone.OK),
        WorkflowEdge.link("n_gate", "n_atlas", label="rejected · feedback",
                          tone=EdgeTone.BAD, loop=True),
        WorkflowEdge.link("n_vector", "n_done"),
    ],
)

RESEARCH_WORKFLOW = Workflow(
    id="research", name="Research Pipeline", status="active", runs=88,
    desc="Iris decomposes a question, sources and cites, then writes a brief.",
    nodes=[
        WorkflowNode(id="r_in", kind=NodeKind.TRIGGER, label="Question (Telegram)", x=60, y=170),
        WorkflowNode(id="r_iris", kind=NodeKind.AGENT, agent="iris", x=300, y=150),
        WorkflowNode(id="r_nova", kind=NodeKind.AGENT, agent="nova", x=560, y=150),
        WorkflowNode(id="r_out", kind=NodeKind.OUTPUT, label="Cited brief", x=820, y=168),
    ],
    edges=[
        WorkflowEdge.link("r_in", "r_iris"),
        WorkflowEdge.link("r_iris", "r_nova", label="data ask"),
        WorkflowEdge.link("r_nova", "r_iris", label="figures", tone=EdgeTone.OK, loop=True),
        WorkflowEdge.link("r_iris", "r_out"),
    ],
)

SUPPORT_WORKFLOW = Workflow(
    id="support", name="Support Triage", status="paused", runs=412,
    desc="Echo greets and triages; resolves from KB or escalates with a summary.",
    nodes=[
        WorkflowNode(id="s_in", kind=NodeKind.TRIGGER, label="Inbound (WhatsApp)", x=60, y=175),
        WorkflowNode(id="s_echo", kind=NodeKind.AGENT, agent="echo", x=300, y=155),
        WorkflowNode(id="s_gate", kind=NodeKind.CONDITION, label="Resolvable?", x=560, y=173),
        WorkflowNode(id="s_kb", kind=NodeKind.OUTPUT, label="Auto-resolved", x=800, y=70),
        WorkflowNode(id="s_esc", kind=NodeKind.OUTPUT, label="Escalated to human", x=800, y=290),
    ],
    edges=[
        WorkflowEdge.link("s_in", "s_echo"),
        WorkflowEdge.link("s_echo", "s_gate"),
        WorkflowEdge.link("s_gate", "s_kb", label="yes · KB", tone=EdgeTone.OK),
        WorkflowEdge.link("s_gate", "s_esc", label="no · escalate", tone=EdgeTone.BAD),
    ],
)

SEED_WORKFLOWS: list[Workflow] = [DEV_WORKFLOW, RESEARCH_WORKFLOW, SUPPORT_WORKFLOW]


SEED_TEMPLATES: list[Template] = [
    Template(id="t_dev", name="Dev Environment", tag="Engineering", agents=3, steps=6,
             accent="#7dd3fc",
             desc="Coder -> Reviewer -> Deployer with a rejection feedback loop."),
    Template(id="t_research", name="Research Pipeline", tag="Knowledge", agents=2, steps=4,
             accent="#fb923c",
             desc="Decompose a question, gather & cite sources, synthesize a brief."),
    Template(id="t_support", name="Support Triage", tag="CX", agents=2, steps=5,
             accent="#34d399",
             desc="Concierge triages inbound chat, resolves from the KB, or escalates."),
    Template(id="t_content", name="Content Factory", tag="Marketing", agents=4, steps=7,
             accent="#c084fc",
             desc="Brief -> Draft -> Edit -> SEO pass. Brand-voice guardrails baked in."),
    Template(id="t_etl", name="Data ETL & Report", tag="Data", agents=2, steps=5,
             accent="#f472b6",
             desc="Scheduled extract, validate, transform, and a daily summary to Slack."),
    Template(id="t_incident", name="Incident Response", tag="Ops", agents=3, steps=6,
             accent="#fb7185",
             desc="Detect -> diagnose -> propose fix -> page a human on sev-1."),
]
