# Yuno backend — verification harness (eval-first)

This is the **verification layer** of Yuno, built before any production wiring so
that every future change is gated by it. It contains the domain model, the
orchestration use cases (workflow engine, guardrails, channel round-trip), and a
deterministic eval harness + test suite that together form the promote gate.

> Status: **complete and green.** SQLite/Postgres persistence, a real Claude
> runtime (`AnthropicRuntime`) with a sandboxed tool executor, **two workflow
> engines** (the custom graph executor + a durable/resumable LangGraph engine),
> async runs with a resume endpoint, a FastAPI REST API, a WebSocket live feed,
> Slack + WhatsApp channels, and the React UI are all wired behind the ports. The
> golden set runs against **both** engines for parity.

## Layout (clean architecture — dependencies point inward)

```text
src/yuno/
  domain/          # entities + invariants (Agent, Workflow graph, Message). No I/O.
    enums.py errors.py models.py messaging.py
  application/     # use cases + ports (interfaces the outer layers implement)
    ports.py            # Runtime, repos, MessageStore, ChannelGateway, Clock
    agents.py           # agent CRUD
    workflow_engine.py  # the custom data-driven graph executor (order, conditions, loops)
    langgraph_engine.py # 2nd engine: same workflow → LangGraph StateGraph + checkpointer
    guardrails.py       # blocked-action / cost-cap / approval enforcement
    channels.py         # external-channel round-trip (Slack / WhatsApp)
    runs.py             # RunService: async start (202) + resume; Engine/RunStore ports
  infrastructure/
    fakes.py         # deterministic in-memory adapters used by the harness
    anthropic_runtime.py  # REAL runtime: Claude tool-use loop behind the Runtime port
    tools/executor.py     # sandboxed tool execution (shell/file/git/python/http) per run
    openclaw/        # alternate runtime adapter (Runtime port) over the OpenClaw CLI
      command.py       # injectable subprocess seam (CommandRunner)
      workspace.py     # render a domain Agent into SOUL.md/AGENTS.md/MEMORY.md/TOOLS.md
      envelope.py      # parse `openclaw --json` + the Yuno control envelope -> AgentResult
      runtime.py       # OpenClawRuntime: one run_agent == one `openclaw agent` turn
    sqlite/          # SQLite/Postgres repos/store/runs (SQLModel) behind the ports + mappers
    slack/ whatsapp/ # ChannelGateway adapters (Socket Mode / Cloud API webhook)
    realtime.py      # FeedBroadcaster: fans engine FeedEvents out to WebSocket clients
    demo_runtime.py  # key-free deterministic runtime so the app runs out of the box
    clock.py         # SystemClock
  api/               # FastAPI app, routes, composition root (outermost layer)
    app.py container.py settings.py deps.py   # container builds the engine + checkpointer
    routes/          # agents, workflows (run→202), monitoring (runs + resume + WS feed), channels
    __main__.py      # `python -m yuno.api` / `yuno-api` — launch the server
  eval/
    seeds.py         # canonical agents + workflows + templates (from design/data.jsx)
    goldenset.py     # declarative scenarios with expected outcomes
    runner.py        # runs scenarios through the REAL engine + fakes, checks outcomes
    __main__.py      # `python -m yuno.eval` — the gate
tests/               # pytest: domain, application, eval, security, infrastructure, api
scripts/verify.py    # single gate: ruff + mypy + pytest --cov + eval
```

The **Runtime** port keeps the boundary clean: the orchestrator owns no agent
logic; the runtime owns no persistence. In production it's `AnthropicRuntime` (a
real Claude tool-use loop); `DemoRuntime` and the OpenClaw adapter sit behind the
same port. The harness implements every port with a deterministic fake
(`ScriptedRuntime`, in-memory repos/store, `FrozenClock`), so runs are offline and
seeded — identical inputs always produce identical runs. The **`Engine`** port is
the second seam: the custom `WorkflowEngine` and the `LangGraphEngine` are
interchangeable (selected by `YUNO_ENGINE`), and the golden set runs against both.

## Setup & run

```powershell
cd backend
python -m venv .venv
./.venv/Scripts/python.exe -m pip install -e ".[dev,server]"

# the promote gate — must be green before shipping any change
./.venv/Scripts/python.exe scripts/verify.py

# just the eval gate (golden scenarios)
./.venv/Scripts/python.exe -m yuno.eval

# just the tests
./.venv/Scripts/python.exe -m pytest --cov
```

### Run the API (single command)

```powershell
# SQLite + demo runtime (no API keys needed); seeds sample agents/workflows
./.venv/Scripts/python.exe -m yuno.api        # serves http://127.0.0.1:8000

# real agent execution (Claude) instead of the demo runtime:
$env:YUNO_RUNTIME = "anthropic"; $env:ANTHROPIC_API_KEY = "sk-ant-…"; ./.venv/Scripts/python.exe -m yuno.api

# durable, resumable runs (LangGraph engine); add YUNO_DATABASE_URL for Postgres-backed checkpoints:
$env:YUNO_ENGINE = "langgraph"; ./.venv/Scripts/python.exe -m yuno.api
```

Key endpoints: `GET /health`, `GET/POST/PUT/DELETE /agents[/{id}]`,
`GET /workflows`, `POST /workflows/{id}/run` (**202 + run_id**, async),
`POST /runs/{id}/resume` (LangGraph engine), `GET /templates`, `GET /runs`,
`GET /runs/{id}` (status), `GET /runs/{id}/messages`, and the live feed at
`ws://127.0.0.1:8000/ws/feed`. Config via env (`YUNO_DB` / `YUNO_DATABASE_URL` /
`YUNO_PG_*`, `YUNO_RUNTIME`, `YUNO_ENGINE`, `YUNO_PORT`, `YUNO_SEED`) — see
`api/settings.py`.

## What the gate proves

| Critical path (from the brief) | Where it's verified |
| --- | --- |
| Agent CRUD | `tests/application/test_agents.py` |
| Workflow execution, **conditional routing + feedback loop** | `goldenset.py` `dev_reject_then_approve`, `test_workflow_engine.py` |
| Loop is configurable, not hardcoded | `dev_approve_first_try` (ships with **0** loops) |
| **Both engines agree** (custom + LangGraph), turn for turn | `test_goldenset.py::test_each_golden_scenario_passes_on_langgraph_engine` |
| **Undecided gate pauses for a human**, never auto-approves | `goldenset.py` `support_gate_pauses_without_verdict` (→ `needs_approval` at the gate) |
| **Durable resume** continues a crashed run from its checkpoint | `tests/application/test_runs_resume.py` |
| Async message delivery **+ persisted trail** | engine persists every handoff; `runner.py` asserts trail == store + contiguous seq |
| External channel round-trip | `test_channels.py`, `support_*` scenarios |
| Guardrails (blocked / cost cap / approval) hold **through the engine** | `tests/security/` |
| Untrusted channel input can't drive a blocked action | `test_channel_security.py` (escalates, never complies) |
| Sandboxed tools stay sandboxed; tool set has no drift | `tests/infrastructure/test_tool_executor.py` (allowlist, path/SSRF, executable⊎declared-only == TOOL_IDS) |
| A non-converging feedback loop fails loud, never hangs | `test_workflow_engine.py` step-budget test |

The flagship scenario is the PRD's Dev Environment: a reviewer **rejects once**
(feedback routes back to the coder via a `loop` edge), then **approves**, and the
deployer ships — yielding a 6-message persisted trail ending at "Shipped to
staging". Both condition branches, an ok-toned research loop, and the
undecided-gate-pauses-for-a-human safety net are also covered — and **every**
scenario is replayed through the LangGraph engine too, so the two engines can't
drift. Each scenario carries a `why` (the business reason it matters), so a test
encodes intent, not just behaviour.

## Extending the harness

- **Add a golden scenario:** append a `Scenario` to `GOLDEN_SET` in `goldenset.py`
  with its runtime `scripts` (per-agent results, turn by turn) and an
  `Expectation`. `test_goldenset.py` runs it automatically.
- **Add a workflow/agent:** add it to `seeds.py`; the graph invariants in
  `domain/models.py` validate it at construction.
- **Add a guardrail:** extend `GuardrailService` and add a case under
  `tests/security/`.
- **Wire a real adapter:** implement the relevant port from `application/ports.py`
  in `infrastructure/` (e.g. a SQLite `MessageStore`, a Slack `ChannelGateway`).
  Inner layers and the golden set don't change.

## Runtimes & engines

**Runtime (who executes an agent turn).** Production uses `AnthropicRuntime`
(`infrastructure/anthropic_runtime.py`): a real Claude tool-use loop behind the
`Runtime` port. The system prompt is built from the agent's persona + memory; the
agent's *granted* tools are offered to the model and executed for real by the
**sandboxed `SandboxToolExecutor`** (`infrastructure/tools/executor.py`) — `shell`,
`file_read`/`file_edit`, `git`, `python`, `http` run in a **per-run temp workdir**
with path confinement, an argv allowlist (`shell=False`, no metacharacter
interpretation), a scrubbed env (deployment secrets stripped), and an SSRF guard on
`http`. The guardrail blocklist is checked *before* execution. The model client is
an injectable `Protocol`, so the runtime is unit-tested offline with a fake (no key,
no spend). `YUNO_RUNTIME` selects `anthropic` / `demo` / `openclaw`.

**Engine (how the graph is walked).** `WorkflowEngine` is the default custom
executor. `LangGraphEngine` (`application/langgraph_engine.py`) compiles the *same*
data-model workflow into a LangGraph `StateGraph` and adds a **checkpointer** so a
run is durable and **resumable** (`RunService.resume` / `POST /runs/{id}/resume`).
The checkpointer is an `InMemorySaver` by default and a `PostgresSaver` when a
Postgres URL is configured (built once in `api/container.py` and shared across
runs). `YUNO_ENGINE` selects `custom` / `langgraph`. Both engines implement the
same `Engine` port and pass the same golden set.

### Alternate runtime — OpenClaw adapter

`infrastructure/openclaw/` implements the `Runtime` port over the OpenClaw **CLI**
(OpenClaw is a Node app, not a Python lib). One `run_agent` call runs one
`openclaw agent ... --json` turn against a workspace rendered from the domain
Agent (`SOUL.md`/`AGENTS.md`/`MEMORY.md`/`TOOLS.md`). The process spawn is behind
an injectable `CommandRunner`, so the adapter is unit-tested offline; the real
binary is only touched by the opt-in integration test.

**Three things to confirm against your installed OpenClaw** (each isolated to one
spot, so a mismatch is a one-line fix — never a rewrite):

1. **CLI flags** — `_build_command` in `runtime.py` assumes
   `openclaw agent --agent <id> --workspace <dir> --message <text> --model <m> --json --local`.
2. **Model ids** — `_MODEL_MAP` in `runtime.py` maps Yuno models to OpenClaw
   `<provider>/<model-id>` strings (best-effort).
3. **`--json` field names** — `envelope.py::extract_reply` tolerantly probes
   likely reply/usage keys and falls back to raw stdout.

Routing decisions (approve/reject, next hop) come from a **Yuno control envelope**:
agents are instructed (via `AGENTS.md`) to append a fenced ` ```yuno {…} ``` ` block
with `verdict`/`route`/`tool_calls`; `envelope.py` parses it. This is how a real
LLM turn yields the structured signal the workflow engine routes on.

To run the live runtime test: install `openclaw`, configure model keys, then
`OPENCLAW_E2E=1 ./.venv/Scripts/python.exe -m pytest tests/infrastructure/test_openclaw_integration.py`.
