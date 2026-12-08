# Yuno: AI Agent Orchestration Platform

Create configurable AI agents, connect them in multi-agent workflows with conditions and feedback loops, run them through a Claude tool-use loop or a key-free demo runtime, and watch every handoff live. Each agent has an autonomy level. Approval gates can pause a run. With the LangGraph engine, a run can resume from its checkpoint: in-process by default, or in Postgres when that database is configured.

![Dev Environment demo on the key-free runtime](docs/dev-environment-run.gif)

Recorded locally in the browser with `YUNO_RUNTIME=demo` and no API key. The clip shows Mission Control, Sentry's blocked action `approve own diffs` and supervised autonomy, then a Test run of the seeded Dev Environment workflow. The trigger is the UI's synthetic text `Manual run from builder`. The run completes at Shipped to staging with 1 loop: Sentry's handoff back to Atlas is marked as a loop, then Vector reaches the output. Live Monitoring replays those handoffs.

![Architecture one-pager](Architecture%20One-Pager.png)

## The problem

Teams that want several agents to work together usually end up with hardcoded pipelines, no way to pause for a human, no record of which agent told which what, and run state that disappears when a process restarts. Yuno stores the workflow (order, conditions, loops) as data, enforces guardrails on every agent turn, and writes agents, workflows, runs, and the message trail to SQLite or Postgres. LangGraph checkpoints stay in-process until a Postgres URL is set.

## What it does

- **Configurable agents.** The agent screen edits personality (the prompt), model, tools, memory, schedule, skills, channels, autonomy, and guardrails. Records persist through the API under `/api/agents`.
- **Workflows as data.** Nodes and edges, including condition nodes and loop edges, live in the database. The Workflows screen (titled Workflow Builder) renders that graph and starts a test run. An empty database is seeded from [`backend/src/yuno/eval/seeds.py`](backend/src/yuno/eval/seeds.py) when `YUNO_SEED` is on (the default): Dev Environment (coder, reviewer, loop back on reject, deployer), Research Pipeline, and Support Triage.
- **Two engines behind one port.** The default custom graph executor, and a LangGraph engine selected with `YUNO_ENGINE=langgraph`. LangGraph compiles the same workflow into a `StateGraph` with a checkpointer. Resume is `POST /api/runs/{id}/resume` (202). The custom engine has no checkpointer; `RunService.resume` rejects that call and tells you to set `YUNO_ENGINE=langgraph`.
- **Three runtimes, one port.** `YUNO_RUNTIME=demo` (default) is key-free and deterministic: a reviewer role rejects on the first turn of a run and approves on the next, so the seeded Dev Environment loop runs without a model key. `YUNO_RUNTIME=anthropic` runs a Claude tool-use loop (`AnthropicRuntime`) and executes the tools it knows how to run in a sandbox. `YUNO_RUNTIME=openclaw` shells out to the `openclaw` CLI. The production image installs that CLI only when built with `--build-arg WITH_OPENCLAW=1`.
- **Channels.** Slack uses Socket Mode when both `YUNO_SLACK_BOT_TOKEN` and `YUNO_SLACK_APP_TOKEN` are set. WhatsApp uses the Cloud API webhook at `/api/channels/whatsapp`; `X-Hub-Signature-256` is checked against the raw body before the payload is trusted. `POST /api/channels/inbound` hits the same `ChannelService`.
- **Async runs and a live feed.** `POST /api/workflows/{id}/run` returns 202 and a `run_id`. The graph runs on a background thread. Events stream on the WebSocket at `/api/ws/feed`. Poll `GET /api/runs/{id}` and read the persisted handoffs at `GET /api/runs/{id}/messages`.

`AnthropicRuntime` maps every configured model id onto a Claude model, counts tokens from the API usage fields, and estimates cost with the rates in [`backend/src/yuno/infrastructure/anthropic_runtime.py`](backend/src/yuno/infrastructure/anthropic_runtime.py). The tool loop is capped at 6 model turns (`_MAX_TURNS`).

## Architecture

```mermaid
flowchart TB
  subgraph uiLayer [UI layer]
    MC[Mission Control]
    AC[Agent Config]
    WF[Workflows]
    MON[Monitoring]
    CC[Channel Chat]
    TPL[Templates]
  end
  MC -->|REST| API[FastAPI backend]
  MON -->|WebSocket| API
  subgraph appLayer [Application layer]
    ENG[Engine port]
    GR[Guardrails]
    RUNS[Async runs and resume]
    CH[Channels]
  end
  API --> ENG
  API --> GR
  API --> RUNS
  API --> CH
  ENG --> RT[Runtime port]
  RT --> SBX[Sandboxed tools]
  RUNS --> STORE[SQLite or Postgres]
  CH --> SLACK[Slack]
  CH --> WA[WhatsApp]
```

The UI is React, TypeScript, and Vite (`frontend/`). The API is FastAPI, mounted at `/api` (`backend/src/yuno/api/app.py`). The engine port is the custom executor or LangGraph. The runtime port is demo, Anthropic, or OpenClaw. The default store is SQLite. A Postgres URL (`YUNO_DATABASE_URL`, or `YUNO_PG_*`) moves the store and the LangGraph checkpointer to Postgres. On AWS, that Postgres instance is the optional RDS database in [`infra/rds.tf`](infra/rds.tf).

## Guardrails, evals, and operations

| Concern | How it is handled | Where |
|---|---|---|
| Autonomy | `autonomous` proceeds. `supervised` pauses when the turn sets `needs_approval`. `manual` pauses when that flag is set or the turn includes a tool call, including when the model omits the flag. | [`backend/src/yuno/domain/enums.py`](backend/src/yuno/domain/enums.py), [`backend/src/yuno/application/guardrails.py`](backend/src/yuno/application/guardrails.py) |
| Decision gate | A condition with several out-edges and no verdict or route raises `ApprovalRequired`. The run status becomes `needs_approval`. | `route_condition_out` in [`backend/src/yuno/application/workflow_engine.py`](backend/src/yuno/application/workflow_engine.py). Both engines call it. |
| Blocked actions | Before a turn is kept, the tool id and the call detail are matched to the agent's blocked list (case-insensitive substring). The sandbox checks shell commands, git args, Python code, and file writes again before they run. | [`backend/src/yuno/application/guardrails.py`](backend/src/yuno/application/guardrails.py), `Guardrails.is_blocked` in [`backend/src/yuno/domain/models.py`](backend/src/yuno/domain/models.py), [`backend/src/yuno/infrastructure/tools/executor.py`](backend/src/yuno/infrastructure/tools/executor.py) |
| Cost cap | After each agent turn, that agent's spend for the run is compared with `guardrails.cost_cap`. Over the cap, the run status becomes `blocked`. The rate-limit string is stored and editable in the UI. The enforced checks are cost, blocked actions, and approval. | `GuardrailService.check_cost` in [`backend/src/yuno/application/guardrails.py`](backend/src/yuno/application/guardrails.py) |
| Tool sandbox | `AnthropicRuntime` runs the tools it can execute in a per-run workdir. Paths must stay inside that directory. Subprocesses use `shell=False`, an argv allowlist, and an environment limited to `PATH`, `HOME`, `LANG`, `LC_ALL`, and `TZ`. `http` is GET only, does not follow redirects, and rejects private, loopback, and link-local targets (including the cloud metadata address). `web_search` returns a labeled stub. `docker`, `browser`, `lint`, `sql`, `email`, and `chart` may be granted on an agent and are logged and left out of the model tool list. | [`backend/src/yuno/infrastructure/tools/executor.py`](backend/src/yuno/infrastructure/tools/executor.py), [`backend/src/yuno/infrastructure/anthropic_runtime.py`](backend/src/yuno/infrastructure/anthropic_runtime.py) |
| Loop safety | Loop edges (`WorkflowEdge.loop`) route work back upstream and increment a loop count. Once a run reaches the step budget of 50 (`DEFAULT_STEP_BUDGET`) without an output, the status becomes `failed`. LangGraph uses that same number as `recursion_limit` and maps `GraphRecursionError` to the same failed status. | [`backend/src/yuno/application/workflow_engine.py`](backend/src/yuno/application/workflow_engine.py), [`backend/src/yuno/application/langgraph_engine.py`](backend/src/yuno/application/langgraph_engine.py) |
| Durability | LangGraph checkpoints after nodes. With no Postgres URL the saver is in-process (`InMemorySaver`), so resume works in that process. A `postgresql` URL uses `PostgresSaver`, which survives restarts. Optional RDS is `enable_rds` (default false) in Terraform. | [`backend/src/yuno/api/container.py`](backend/src/yuno/api/container.py), [`backend/src/yuno/application/langgraph_engine.py`](backend/src/yuno/application/langgraph_engine.py), [`infra/rds.tf`](infra/rds.tf) |
| Eval gate | [`backend/scripts/verify.py`](backend/scripts/verify.py) runs ruff, strict mypy, pytest with a coverage report, then `python -m yuno.eval`. Pytest runs all 6 golden scenarios on the custom engine and again on LangGraph. The eval CLI runs those 6 through the custom engine. CI job `backend-gate` runs this script. | [`backend/src/yuno/eval/goldenset.py`](backend/src/yuno/eval/goldenset.py), [`backend/tests/eval/test_goldenset.py`](backend/tests/eval/test_goldenset.py), [`.github/workflows/ci.yml`](.github/workflows/ci.yml) |
| Infrastructure | Terraform defines a VPC, ECR, ECS Fargate, an ALB, EFS, S3, CloudFront, CloudWatch logs, Secrets Manager, and optional RDS. CI job `terraform-validate` runs `terraform fmt -check -recursive`, then `terraform init -backend=false` and `terraform validate`. | [`infra/`](infra/), [`.github/workflows/ci.yml`](.github/workflows/ci.yml) |

Fargate `desired_count` defaults to 1. The live feed is in-process, and the default SQLite file is a single writer (`infra/variables.tf`).

## What the tests lock in

The golden set in [`backend/src/yuno/eval/goldenset.py`](backend/src/yuno/eval/goldenset.py) has six scenarios:

| Scenario id | What it locks |
|---|---|
| `dev_reject_then_approve` | Reviewer rejects, feedback returns to the coder, a later approval ships |
| `dev_approve_first_try` | A clean diff ships with loop count 0 |
| `research_loops_once_then_briefs` | A research loop runs once, then the brief is the terminal output |
| `support_resolved_from_kb` | The resolvable branch ends at Auto-resolved |
| `support_escalates_billing` | The other branch ends at Escalated to human |
| `support_gate_pauses_without_verdict` | No verdict or route pauses at the support gate with `needs_approval` |

[`backend/tests/application/test_runs_resume.py`](backend/tests/application/test_runs_resume.py) simulates a mid-run failure and checks that LangGraph resume continues from the checkpoint. The same test rejects resume when the engine has no checkpoint.

This repo does not publish a pass rate, coverage percentage, or business metric. Scenario counts above are the length of `GOLDEN_SET` and the assertions in that test file.

## Quickstart

Prerequisites: Python 3.12 or newer (`requires-python` in [`backend/pyproject.toml`](backend/pyproject.toml); CI uses 3.12) and Node 18 or newer (CI uses Node 20). Local frontend installs use pnpm. The lockfile is [`frontend/pnpm-lock.yaml`](frontend/pnpm-lock.yaml).

```bash
# Backend: SQLite, demo runtime, seed agents and workflows when no agents exist yet
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,server]"
python -m yuno.api
```

The API listens on `http://127.0.0.1:8000` (`YUNO_HOST` / `YUNO_PORT`). Health is `GET /api/health`.

```bash
# Frontend, second terminal
cd frontend
pnpm install
pnpm dev
```

Vite serves `http://127.0.0.1:5173` (port set in [`frontend/vite.config.ts`](frontend/vite.config.ts)). In dev, the client calls `http://127.0.0.1:8000/api` unless `VITE_API` is set.

On Windows, [`dev.ps1`](dev.ps1) starts both processes after the backend venv exists at `backend/.venv` and `pnpm install` has been run in `frontend/`.

Real Claude execution:

```bash
export YUNO_RUNTIME=anthropic
export ANTHROPIC_API_KEY="your key"
python -m yuno.api
```

Durable engine. Checkpoints stay in-process until a Postgres URL is configured:

```bash
export YUNO_ENGINE=langgraph
# optional, required for checkpoints that survive a restart:
# export YUNO_DATABASE_URL="postgresql+psycopg://user:pass@host:5432/yuno"
```

Slack needs `YUNO_SLACK_BOT_TOKEN` and `YUNO_SLACK_APP_TOKEN`. WhatsApp needs `YUNO_WA_PHONE_NUMBER_ID`, `YUNO_WA_ACCESS_TOKEN`, `YUNO_WA_VERIFY_TOKEN`, and `YUNO_WA_APP_SECRET`. With none of the channel variables set, outbound delivery uses a null gateway. The runtime stays `demo` unless `YUNO_RUNTIME` is changed.

OpenClaw:

```bash
export YUNO_RUNTIME=openclaw
```

Promote gate, from a machine with the backend extra installed:

```bash
cd backend && python scripts/verify.py
cd frontend && pnpm build
```

`pnpm build` runs `tsc && vite build`. CI does not call pnpm. The `frontend-build` job uses Node 20, runs `npm ci || npm install`, then `npm run build`, which is the same `tsc && vite build` script.

## AWS

The runbook is [`DEPLOY-AWS.md`](DEPLOY-AWS.md). Terraform is in [`infra/`](infra/). CloudFront serves the SPA at `/` and proxies `/api/*`, including the WebSocket, to the ALB. Set `engine = "langgraph"` and `enable_rds = true` when checkpoints should live in RDS. `enable_rds` defaults to false.

## Tech stack

Python 3.12+, FastAPI, LangGraph, the Anthropic SDK, SQLite or Postgres, React 18, TypeScript, Vite 5, WebSocket, Slack Socket Mode (`slack-sdk`), WhatsApp Cloud API webhooks, Docker, Terraform, and AWS (CloudFront, S3, ECS Fargate, ALB, EFS, ECR, optional RDS, Secrets Manager).

## Repository layout

```text
backend/          Python package yuno: domain, application, infrastructure, api, eval
frontend/         React + TypeScript + Vite SPA
infra/            Terraform
design/           Original UI reference (not the production app)
DEPLOY-AWS.md     AWS runbook
dev.ps1           Windows helper that starts the API and Vite
```

Architecture notes that ship with the repo: [`Architecture.html`](Architecture.html) and [`Yuno Architecture.pptx`](Yuno%20Architecture.pptx).

## License

[MIT](LICENSE) © 2026 Pavan Komateedi.
