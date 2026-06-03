# Optional secrets, created only when a value is supplied. Each becomes a
# Secrets Manager secret and is injected into the container as an env var via the
# task definition's `secrets` block (see ecs.tf). When unset, the app falls back
# to the key-free demo runtime with Slack disabled.
#
# for_each iterates over the secret *names* (a non-sensitive set) — Terraform
# forbids using sensitive values as for_each keys. The sensitive values are
# looked up by key inside the resource body, which is allowed.

locals {
  secret_values = {
    ANTHROPIC_API_KEY    = var.anthropic_api_key
    YUNO_SLACK_BOT_TOKEN = var.slack_bot_token
    YUNO_SLACK_APP_TOKEN = var.slack_app_token
    YUNO_WA_ACCESS_TOKEN = var.wa_access_token
    YUNO_WA_VERIFY_TOKEN = var.wa_verify_token
    YUNO_WA_APP_SECRET   = var.wa_app_secret
  }
  secret_names = [
    "ANTHROPIC_API_KEY", "YUNO_SLACK_BOT_TOKEN", "YUNO_SLACK_APP_TOKEN",
    "YUNO_WA_ACCESS_TOKEN", "YUNO_WA_VERIFY_TOKEN", "YUNO_WA_APP_SECRET",
  ]
  # Iterate a literal (non-sensitive) name list and use `nonsensitive()` on the
  # "is it set?" test, so the key set is non-sensitive — required because for_each
  # keys can't be sensitive. Whether a secret is provided is not itself a secret.
  active_secret_names = toset([
    for name in local.secret_names : name
    if nonsensitive(local.secret_values[name] != "")
  ])
}

resource "aws_secretsmanager_secret" "app" {
  for_each = local.active_secret_names
  name     = "${var.project}/${each.key}"
}

resource "aws_secretsmanager_secret_version" "app" {
  for_each      = local.active_secret_names
  secret_id     = aws_secretsmanager_secret.app[each.key].id
  secret_string = local.secret_values[each.key]
}
