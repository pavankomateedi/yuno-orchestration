variable "region" {
  description = "AWS region for all resources except the CloudFront cert."
  type        = string
  default     = "us-east-1"
}

variable "project" {
  description = "Name prefix for all resources."
  type        = string
  default     = "yuno"
}

variable "image_tag" {
  description = "Backend container image tag to deploy (pushed to the created ECR repo)."
  type        = string
  default     = "latest"
}

variable "desired_count" {
  description = "Number of Fargate tasks. Keep at 1 — the live feed holds in-process state and SQLite is single-writer. Scale-out needs Postgres + Redis."
  type        = number
  default     = 1
}

variable "task_cpu" {
  description = "Fargate task CPU units (256 = 0.25 vCPU)."
  type        = string
  default     = "512"
}

variable "task_memory" {
  description = "Fargate task memory (MiB)."
  type        = string
  default     = "1024"
}

variable "runtime" {
  description = "Agent runtime: 'demo' (key-free, default) or 'openclaw' (needs anthropic_api_key + an image built WITH_OPENCLAW=1)."
  type        = string
  default     = "demo"
}

variable "engine" {
  description = "Workflow engine: 'custom' (default) or 'langgraph' (durable, resumable; pairs with enable_rds for a Postgres checkpointer)."
  type        = string
  default     = "custom"
}

# RDS is BILLED (~$15-30/mo for db.t4g.micro). It is created only when this is
# true. When true, the app uses Postgres for both its store and the LangGraph
# checkpointer (durable, resumable runs); when false it stays on SQLite/EFS.
variable "enable_rds" {
  description = "Create an RDS Postgres instance and point the app at it. BILLED — leave false unless you want durable Postgres-backed runs."
  type        = bool
  default     = false
}

variable "db_instance_class" {
  description = "RDS instance class. db.t4g.micro is the cheapest burstable option."
  type        = string
  default     = "db.t4g.micro"
}

variable "db_allocated_storage" {
  description = "RDS allocated storage in GiB."
  type        = number
  default     = 20
}

variable "anthropic_api_key" {
  description = "Optional. Stored in Secrets Manager and injected only when set (for the openclaw runtime)."
  type        = string
  default     = ""
  sensitive   = true
}

variable "slack_bot_token" {
  description = "Optional Slack xoxb- token. Injected via Secrets Manager when set."
  type        = string
  default     = ""
  sensitive   = true
}

variable "slack_app_token" {
  description = "Optional Slack xapp- token (Socket Mode). Injected via Secrets Manager when set."
  type        = string
  default     = ""
  sensitive   = true
}

# WhatsApp Cloud API. phone_number_id is not secret (it's in the send URL) and is
# injected as a plain env var; the rest are secrets.
variable "wa_phone_number_id" {
  description = "WhatsApp Cloud API business phone number id (non-secret)."
  type        = string
  default     = ""
}

variable "wa_access_token" {
  description = "WhatsApp Cloud API Bearer access token."
  type        = string
  default     = ""
  sensitive   = true
}

variable "wa_verify_token" {
  description = "Verify token echoed in the GET webhook handshake."
  type        = string
  default     = ""
  sensitive   = true
}

variable "wa_app_secret" {
  description = "Meta app secret; signs inbound webhook POSTs (X-Hub-Signature-256)."
  type        = string
  default     = ""
  sensitive   = true
}
