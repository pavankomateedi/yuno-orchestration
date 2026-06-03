# Deploying Yuno to AWS

Yuno on AWS is: **CloudFront + S3** for the React SPA, **ECS Fargate + ALB** for
the FastAPI backend (the ALB speaks WebSocket for the live feed), and **EFS** for
the SQLite database so it survives restarts. One CloudFront distribution is the
public entry point — it serves the SPA at `/` and proxies `/api/*` (including the
WebSocket) to the ALB, so the browser sees a single origin.

```text
                ┌──────────── CloudFront (https) ────────────┐
   browser ───► │  /        → S3  (React SPA)                 │
                │  /api/*   → ALB → Fargate task (FastAPI)    │
                └─────────────────────────────┬───────────────┘
                                              │ EFS mount /data (SQLite, default)
                                              │ — or — RDS Postgres (enable_rds)
                                       store + LangGraph run-state checkpoints
        outbound only ──► Slack (Socket Mode), Anthropic API (Claude runtime)
```

> **Runtime:** defaults to the key-free **demo runtime** (works with zero secrets).
> For real agent execution set `runtime = "anthropic"` *and* provide
> `anthropic_api_key` (stored in Secrets Manager, injected as `ANTHROPIC_API_KEY`).
> The OpenClaw adapter is also available (`runtime = "openclaw"` + build with
> `--build-arg WITH_OPENCLAW=1`).
>
> **Engine:** defaults to the custom executor (`engine = "custom"`). Set
> `engine = "langgraph"` for the durable, resumable engine — pair it with
> `enable_rds = true` (below) so checkpoints survive task restarts.
>
> **Single task by design.** The live feed holds in-process state, so
> `desired_count = 1`. With SQLite (default) it's also a single writer; moving to
> RDS Postgres lifts that constraint, but scaling the feed horizontally still needs
> Redis to fan out events.

## Prerequisites

- An AWS account + credentials (`aws configure`), AWS CLI v2
- Terraform ≥ 1.5
- Docker (to build the backend image)
- Node/pnpm (to build the frontend)

## 1. Provision the base infrastructure

This creates the ECR repo, VPC, EFS, ALB, ECS cluster, S3 + CloudFront. The
service will be created pointing at an image tag you push in step 2.

```bash
cd infra
cp example.tfvars terraform.tfvars     # edit if you want openclaw/Slack
terraform init
terraform apply                        # note the outputs
```

Key outputs: `ecr_repository_url`, `frontend_bucket`,
`cloudfront_distribution_id`, and `app_url`.

## 2. Build & push the backend image

```bash
ECR=$(terraform -chdir=infra output -raw ecr_repository_url)
REGION=$(terraform -chdir=infra output -raw region 2>/dev/null || echo us-east-1)
aws ecr get-login-password --region "$REGION" | docker login --username AWS --password-stdin "$ECR"

# The default image already supports the demo AND the Anthropic (Claude) runtime —
# pick the runtime with `runtime = "anthropic"` + `anthropic_api_key` in tfvars,
# no special build needed:
docker build -t "$ECR:v1" backend
# …only the OpenClaw adapter needs to be baked in at build time:
# docker build --build-arg WITH_OPENCLAW=1 -t "$ECR:v1" backend

docker push "$ECR:v1"
terraform -chdir=infra apply -var image_tag=v1   # rolls the service to the new image
```

## 3. Build & deploy the frontend

The SPA build is API-agnostic — it calls `/api` same-origin, so no rebuild per
environment is needed.

```bash
cd frontend && pnpm install && pnpm build && cd ..
BUCKET=$(terraform -chdir=infra output -raw frontend_bucket)
DIST=$(terraform -chdir=infra output -raw cloudfront_distribution_id)

aws s3 sync frontend/dist "s3://$BUCKET" --delete
aws cloudfront create-invalidation --distribution-id "$DIST" --paths "/*"
```

Open the `app_url` output. The dashboard loads, **Workflows → Test run** executes
the multi-agent pipeline, **Monitoring** shows the live WebSocket feed, and
**Channel Chat** round-trips through an agent.

`scripts/deploy-aws.sh` wraps steps 2–3 for redeploys.

## Updating

- **Backend code:** rebuild + push a new tag, `terraform apply -var image_tag=<tag>`.
- **Frontend:** `pnpm build`, `s3 sync`, CloudFront invalidation.

## Durable, resumable runs (RDS Postgres + LangGraph) — billed

By default the app runs on SQLite/EFS with the custom engine. To make runs durable
and resumable across task restarts, switch on the LangGraph engine **and** an RDS
Postgres instance:

```hcl
# terraform.tfvars
engine     = "langgraph"
enable_rds = true          # BILLED — provisions RDS Postgres
```

```bash
terraform -chdir=infra apply
```

What this provisions (`infra/rds.tf`, all gated behind `enable_rds`): an RDS
Postgres 16 `db.t4g.micro` (not publicly accessible; its security group accepts
5432 only from the Fargate task SG), a DB subnet group, and a generated password
in Secrets Manager (`yuno/YUNO_PG_PASSWORD`). The task definition then receives
`YUNO_PG_HOST/PORT/USER/DB` (plain env) + `YUNO_PG_PASSWORD` (secret) and
`YUNO_ENGINE=langgraph`, so both the **store** and the **LangGraph run-state
checkpoints** live in Postgres. A run that times out or crashes can be continued
with `POST /api/runs/{id}/resume`; the checkpoint round-trips through RDS.

> **Cost:** RDS `db.t4g.micro` is roughly **$15–30/mo** on top of the base infra,
> billed until you set `enable_rds = false` (and apply) or `terraform destroy`.
> The endpoint is exposed as the `rds_endpoint` output.

## Enabling Slack on AWS

Set `slack_bot_token` / `slack_app_token` in `terraform.tfvars` and `apply`.
They're stored in Secrets Manager and injected into the task. Socket Mode is
outbound-only, so no inbound rules/webhook URLs are required. (See the root
README for creating the Slack app + scopes.)

## Teardown

```bash
terraform -chdir=infra destroy
```

`force_destroy`/`force_delete` are set on the S3 bucket and ECR repo so destroy
won't block on contents. EFS (with the SQLite DB) is deleted too, and if
`enable_rds` is on, the RDS instance is destroyed without a final snapshot
(`skip_final_snapshot = true`) — back up first if you care about the data.

## Notes / honesty

- The Terraform passes `terraform init` + `validate` + `fmt -check` (Terraform
  v1.15, AWS provider ~5.40) and **has been applied live** (a private AWS account,
  us-east-2) — including the `enable_rds = true` durable path, verified end-to-end
  (a run halted at a decision gate, then `POST /runs/{id}/resume` replayed it from
  the RDS checkpoint). Still, run `terraform plan` first to review the change set
  before applying to your own account.
- Costs: ALB (~$16/mo) + Fargate (1 small task) + EFS + CloudFront are the base
  line items; `enable_rds = true` adds RDS (~$15–30/mo). `terraform destroy`
  removes them all.
- HTTPS uses the default `*.cloudfront.net` certificate — no domain/ACM needed.
  For a custom domain, add an ACM cert in us-east-1 (the `us_east_1` provider
  alias is already declared) + a CloudFront alias + Route 53 record.
