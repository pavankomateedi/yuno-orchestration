# Yuno — AI Agent Orchestration Platform

Create AI agents, configure how they behave (personality, model, tools, memory,
schedule, skills, interaction rules, guardrails), connect them into **multi-agent
workflows** with conditions and feedback loops, run them on a real agent runtime,
chat with one through **Slack**, and watch everything live.

This repo contains the working implementation. The original design reference lives
in [`design/`](design/) and the architecture rationale in
[`Architecture.html`](Architecture.html) / [`Yuno Architecture.pptx`](Yuno%20Architecture.pptx).

![Architecture](Architecture%20One-Pager.png)

---

## Architecture

Four layers, dependencies pointing inward — the boundaries the brief grades on.
The orchestrator owns no agent logic; the runtime owns no persistence.

```text
┌───────────────────────────── UI layer ─────────────────────────────┐
│  React + TypeScript + Vite  (frontend/)                             │
│  Mission Control · Agent Config · Workflow Builder · Monitoring ·   │
│  Channel Chat        — talks REST + WebSocket to the backend        │
└──────────────┬─────────────────────────────────────────────────────┘
               │  REST (CRUD, run)            WebSocket (live feed)
┌──────────────▼───────────── Orchestration backend ─────────────────┐
│  Python · FastAPI  (backend/src/yuno/api)                          │
│  application/  TWO engines behind one Engine port: custom graph      │
│                executor + LangGraph (durable, resumable) ·          │
│                guardrails · channels · runs (async 202 + resume) ·  │
│                agents — + PORTS                                     │
│  domain/       pure entities + invariants (no framework/I-O)        │
└───────┬─────────────────────────────────┬──────────────────────────┘
        │ Runtime port                     │ repository / store / checkpoint ports
┌───────▼──────────────┐          ┌────────▼───────────────────────────┐
│  Agent runtime        │          │  Persistence — SQLite (default) or  │
│  Claude API + tool     │          │  Postgres/RDS. agents · workflows · │
│  loop (Anthropic) via  │          │  message trail · run history +      │
│  a swappable Runtime   │          │  LangGraph run-state checkpoints.   │
│  port (+ demo/fake)    │          │  Behind repository/checkpoint ports.│
└───────────────────────┘          └─────────────────────────────────────┘
        │ sandboxed tool calls (shell/file/git/python/http in a per-run temp workdir)
┌───────▼──────────────────────────────────────────────────────────────┐
│  External channel — Slack (Socket Mode) + WhatsApp (Cloud API webhook) │
│  a human DMs the agent; the same ChannelService backs the REST path    │
└────────────────────────────────────────────────────────────────────────┘
```

**Why these choices** (full rationale in `Architecture.html`):

- **Runtime → Claude API + a tool-execution loop (the OpenClaw tradeoff).** The
  brief names OpenClaw as the runtime. We evaluated it and hit a hard wall: the
  `openclaw` package on npm is an **empty placeholder** (`v0.0.1`,
  `"description": "Empty placeholder package"`, ships no CLI — verified by
  probing the built image), and the real OpenClaw distribution is an **always-on
  daemon** installed via a shell script — architecturally mismatched to a
  stateless, one-shot container. Rather than fake it, we satisfy the *actual*
  requirement ("the runtime must actually execute agent logic — not a UI mockup")
  with a **direct Anthropic integration**: `AnthropicRuntime`
  ([backend/src/yuno/infrastructure/anthropic_runtime.py](backend/src/yuno/infrastructure/anthropic_runtime.py))
  runs a real Claude tool-use loop — system prompt from the agent's
  persona+memory, the agent's granted tools offered to the model, tools executed
  for real in a sandbox, results fed back, repeat — returning genuine replies +
  routing verdicts + real token/cost. It sits behind a `Runtime` **port**, so the
  OpenClaw adapter (and its offline tests) remains as a documented seam, a
  key-free `DemoRuntime` lets the app run with zero setup, and
  `YUNO_RUNTIME=anthropic` switches on real execution. Swapping runtimes never
  touches the engine, guardrails, channels, or eval harness.
- **Tools → executable, sandboxed.** `shell`/`file_edit`/`file_read`/`git`/`python`
  run in a **per-run temp workdir** with path-confinement (no `..`/absolute escape),
  `shell=False` + an argv allowlist (no metacharacter interpretation), a scrubbed
  env (deployment secrets stripped), and the agent's guardrail blocklist enforced
  *before* execution; `http` is GET-only with an SSRF guard (no private/loopback/IMDS
  targets); `kb_search` reads the agent's memory. A test pins that the set of
  executable tools plus the explicitly declared-only ones exactly equals the domain
  tool ids — so a granted tool can never silently be a no-op. See
  [backend/src/yuno/infrastructure/tools/executor.py](backend/src/yuno/infrastructure/tools/executor.py).
- **Backend → Python + FastAPI.** Eval-first workflow and the team's Python depth.
  Cost: types are shared with the UI by hand (small, hand-written `types.ts`)
  rather than one schema.
- **Persistence → SQLite behind a repository interface, Postgres/RDS for durable
  runs.** Runs fully local from one command; set `YUNO_DATABASE_URL`/`YUNO_PG_*`
  (or `enable_rds=true` on AWS) to move the store *and* the LangGraph run-state
  checkpoints onto Postgres — no inner layer changes.
- **Transport → WebSocket.** Bidirectional, so the UI can also send control later.
- **Workflow engine → two engines behind one `Engine` port.** Order, conditions
  and loops are *data* (nodes + edges in the DB) — "configurable, not hardcoded".
  The default **custom graph executor** is fully self-contained; a second
  **LangGraph engine** (`YUNO_ENGINE=langgraph`) compiles the *same* data-model
  workflow into a `StateGraph` with a **checkpointer**, so a run that times out or
  crashes can be **resumed from its last checkpoint** (`POST /runs/{id}/resume`).
  Both engines satisfy the identical golden set, turn for turn (dual-engine gate).
- **Runs are async + human-gated.** `POST /workflows/{id}/run` returns **202 with a
  `run_id` immediately** and executes in the background (so a multi-agent run never
  trips the CloudFront/ALB origin timeout); progress streams over the WebSocket and
  final state is polled via `GET /runs/{id}`. A **decision gate with no verdict
  pauses for a human** (`needs_approval`) rather than silently auto-approving.

---

## Run it (local, one command each)

Prereqs: Python 3.12+ and Node 18+ (pnpm).

```powershell
# 1. Backend API  (SQLite + demo runtime, seeds sample agents/workflows)
cd backend
python -m venv .venv
./.venv/Scripts/python.exe -m pip install -e ".[dev,server]"
./.venv/Scripts/python.exe -m yuno.api            # http://127.0.0.1:8000

# 2. Frontend  (in a second terminal)
cd frontend
pnpm install
pnpm dev                                           # http://127.0.0.1:5173
```

Open the UI, click an agent to configure it, open **Workflows → Test run** to watch
the Dev pipeline execute (coder → reviewer → loops on reject → deployer ships),
**Monitoring** for the live feed, and **Channel Chat** to message an agent.

Convenience: [`dev.ps1`](dev.ps1) starts both. For **real agent execution**, set
`YUNO_RUNTIME=anthropic` + `ANTHROPIC_API_KEY=sk-ant-…` before launching the API —
agents then call Claude and run real (sandboxed) tools. For the **durable,
resumable engine**, set `YUNO_ENGINE=langgraph` (point `YUNO_DATABASE_URL` at
Postgres to persist checkpoints across restarts; otherwise they live in-process).
For a **live channel**,
add `YUNO_SLACK_BOT_TOKEN`+`YUNO_SLACK_APP_TOKEN` (Slack) and/or
`YUNO_WA_PHONE_NUMBER_ID`+`YUNO_WA_ACCESS_TOKEN`+`YUNO_WA_VERIFY_TOKEN`+`YUNO_WA_APP_SECRET`
(WhatsApp). With none set, the app runs on a key-free demo runtime + Null channel.

### Verify (the promote gate)

```powershell
cd backend && ./.venv/Scripts/python.exe scripts/verify.py   # ruff + mypy + pytest + eval
cd frontend && pnpm build                                     # typecheck + production build
```

The backend gate runs ruff, strict mypy, the full pytest suite, and the **eval
golden set** (6 scenarios, run against **both** engines for parity) — including the
flagship reject→feedback→approve→ship loop and the undecided-gate-pauses-for-a-human
safety net. Durable **resume** has its own regression
([`tests/application/test_runs_resume.py`](backend/tests/application/test_runs_resume.py):
a run crashes mid-flight, then resumes from its checkpoint). Nothing ships unless
it's green. See [`backend/README.md`](backend/README.md) for the full harness.

---

## Deploy to AWS

Production runs on **CloudFront + S3** (SPA), **ECS Fargate + ALB** (FastAPI,
WebSocket-capable), and **EFS** (persistent SQLite) — defined in Terraform under
[`infra/`](infra/). One CloudFront distribution serves the SPA at `/` and proxies
`/api/*` (incl. the live feed WebSocket) to the ALB, so the app is single-origin.

```bash
cd infra && terraform init && terraform apply        # base infra
scripts/deploy-aws.sh v1                              # build+push image, roll service, publish SPA
```

**Durable mode (optional, billed).** Set `enable_rds = true` + `engine = "langgraph"`
in `terraform.tfvars` to provision an **RDS Postgres** instance; the app then keeps
its store and LangGraph run-state checkpoints in Postgres, so runs survive task
restarts and are resumable across them. RDS is ~$15–30/mo on top of the base infra
until `terraform destroy` (or `enable_rds = false`). Left off, the app stays on
SQLite/EFS with in-process checkpoints.

Full runbook (image build, Slack on AWS, durable RDS mode, teardown):
[`DEPLOY-AWS.md`](DEPLOY-AWS.md). The app is portable — the backend reads its DB
from `YUNO_DATABASE_URL`/`YUNO_PG_*`/SQLite path and its runtime/engine/channel from
env, so the same image runs locally, on AWS, or elsewhere.

---

## Agent communication & the conversation trail

`POST /workflows/{id}/run` accepts the run and returns **202 + a `run_id`
immediately**; the graph executes in a background thread (so a long multi-agent run
never trips an origin timeout). Each agent turn is dispatched to the runtime, every
agent→agent handoff is **persisted** to the message store (the exact log the
monitoring view renders), conditions route on the agent's verdict, and `loop` edges
send feedback back upstream (with a step budget so a non-converging loop fails loud
rather than hangs). Guardrails (blocked actions, cost cap, approval) are enforced on
every turn; a decision gate with **no verdict pauses for a human** (`needs_approval`)
instead of auto-approving. Poll `GET /runs/{id}` for status and
`GET /runs/{id}/messages` for the full trail. On the LangGraph engine, a stalled or
crashed run can be continued from its last checkpoint with
`POST /runs/{id}/resume`.

A human chats an agent via **Slack** (Socket Mode, outbound) or **WhatsApp** (Cloud
API webhook at `/api/channels/whatsapp`, `X-Hub-Signature-256` verified), or
`POST /channels/inbound`; all go through the same `ChannelService`, which applies
the agent's guardrails (e.g. a support bot asked for a refund **escalates** instead
of complying) and persists the exchange.

---

## Extending

**Add a workflow template** — append a `Template` to `SEED_TEMPLATES` and a
`Workflow` (nodes + edges) to `SEED_WORKFLOWS` in
[`backend/src/yuno/eval/seeds.py`](backend/src/yuno/eval/seeds.py); the graph
invariants validate it at construction. Add a golden `Scenario` in `goldenset.py`
to lock in its behaviour. It appears in the API/UI automatically.

**Add a messaging channel** — implement the `ChannelGateway` port
([`application/ports.py`](backend/src/yuno/application/ports.py)) in a new
`infrastructure/<channel>/` module (model `SlackGateway` in
[`infrastructure/slack/`](backend/src/yuno/infrastructure/slack/), or
[`infrastructure/whatsapp/`](backend/src/yuno/infrastructure/whatsapp/) for an
inbound-webhook channel), register it in
`api/container.py::_build_channel_gateway` (the `CompositeChannelGateway` routes
per channel so multiple coexist), and add the channel to the `Channel` enum. The
`ChannelService` round-trip and tests are channel-agnostic.

**Add an executable tool** — add a JSON-schema entry to `TOOL_SCHEMAS` and a
handler to `SandboxToolExecutor._dispatch` in
[`infrastructure/tools/executor.py`](backend/src/yuno/infrastructure/tools/executor.py),
and the tool id to `TOOL_IDS` in `domain/enums.py`. The `AnthropicRuntime`
automatically offers any granted tool to the model and runs it sandboxed; the
guardrail blocklist applies for free.

**Add an agent-configurable dimension** — add the field to the `Agent` entity
([`domain/models.py`](backend/src/yuno/domain/models.py)) with its invariant; it
flows through the JSON-blob persistence and the API unchanged. Add a UI control in
[`frontend/src/views/AgentDetail.tsx`](frontend/src/views/AgentDetail.tsx).

---

## Repository layout

```text
backend/    Python: domain, application (custom + langgraph engines / guardrails /
            channels / runs), infrastructure (anthropic_runtime, tools sandbox,
            sqlite, openclaw, slack, whatsapp, realtime), api (FastAPI),
            eval (golden set)
frontend/   React + TS + Vite SPA (the six screens), design tokens from design/styles.css
design/     original HTML/JSX design reference (not production code)
```

---

## License

[MIT](LICENSE) © 2026 Pavan Komateedi.
