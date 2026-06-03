# ECS Fargate service running the FastAPI backend, mounting EFS at /data and
# pulling secrets from Secrets Manager. One task by default (in-process feed
# state + single-writer SQLite).

data "aws_region" "current" {}

resource "aws_ecs_cluster" "main" {
  name = "${var.project}-cluster"
}

resource "aws_cloudwatch_log_group" "backend" {
  name              = "/ecs/${var.project}-backend"
  retention_in_days = 14
}

# ---- IAM ----
data "aws_iam_policy_document" "assume_ecs" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ecs-tasks.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "execution" {
  name               = "${var.project}-execution"
  assume_role_policy = data.aws_iam_policy_document.assume_ecs.json
}

resource "aws_iam_role_policy_attachment" "execution_base" {
  role       = aws_iam_role.execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

# Allow the execution role to read the (optional) secrets it injects — the app
# secrets plus the RDS password when enabled.
resource "aws_iam_role_policy" "execution_secrets" {
  count = length(local.all_secret_arns) > 0 ? 1 : 0
  name  = "${var.project}-read-secrets"
  role  = aws_iam_role.execution.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["secretsmanager:GetSecretValue"]
      Resource = local.all_secret_arns
    }]
  })
}

resource "aws_iam_role" "task" {
  name               = "${var.project}-task"
  assume_role_policy = data.aws_iam_policy_document.assume_ecs.json
}

# ---- Task definition ----
resource "aws_ecs_task_definition" "backend" {
  family                   = "${var.project}-backend"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = var.task_cpu
  memory                   = var.task_memory
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.task.arn

  volume {
    name = "data"
    efs_volume_configuration {
      file_system_id     = aws_efs_file_system.data.id
      transit_encryption = "ENABLED"
      authorization_config {
        access_point_id = aws_efs_access_point.data.id
        iam             = "DISABLED"
      }
    }
  }

  container_definitions = jsonencode([
    {
      name         = "backend"
      image        = "${aws_ecr_repository.backend.repository_url}:${var.image_tag}"
      essential    = true
      portMappings = [{ containerPort = 8000, protocol = "tcp" }]
      environment = concat([
        { name = "YUNO_RUNTIME", value = var.runtime },
        { name = "YUNO_ENGINE", value = var.engine },
        { name = "YUNO_SEED", value = "1" },
        { name = "YUNO_HOST", value = "0.0.0.0" },
        { name = "YUNO_PORT", value = "8000" },
        ],
        # Postgres (RDS) when enabled — the app store + LangGraph checkpointer go
        # to Postgres; otherwise SQLite on the EFS mount.
        var.enable_rds ? [
          { name = "YUNO_PG_HOST", value = aws_db_instance.main[0].address },
          { name = "YUNO_PG_PORT", value = tostring(aws_db_instance.main[0].port) },
          { name = "YUNO_PG_USER", value = "yuno" },
          { name = "YUNO_PG_DB", value = "yuno" },
          ] : [
          { name = "YUNO_DB", value = "/data/yuno.db" },
        ],
        var.wa_phone_number_id == "" ? [] : [
          { name = "YUNO_WA_PHONE_NUMBER_ID", value = var.wa_phone_number_id },
      ])
      secrets = concat([
        for k in local.active_secret_names : {
          name      = k
          valueFrom = aws_secretsmanager_secret.app[k].arn
        }
        ], var.enable_rds ? [
        { name = "YUNO_PG_PASSWORD", valueFrom = aws_secretsmanager_secret.db_password[0].arn },
      ] : [])
      mountPoints = [{ sourceVolume = "data", containerPath = "/data", readOnly = false }]
      logConfiguration = {
        logDriver = "awslogs"
        options = {
          "awslogs-group"         = aws_cloudwatch_log_group.backend.name
          "awslogs-region"        = data.aws_region.current.name
          "awslogs-stream-prefix" = "backend"
        }
      }
    }
  ])
}

resource "aws_ecs_service" "backend" {
  name            = "${var.project}-backend"
  cluster         = aws_ecs_cluster.main.id
  task_definition = aws_ecs_task_definition.backend.arn
  desired_count   = var.desired_count
  launch_type     = "FARGATE"

  # SQLite on EFS is a single writer, and the live feed holds in-process state.
  # Force stop-before-start on deploys so two tasks never mount the same DB file
  # concurrently (the rolling default of 100%/200% would overlap them). This
  # accepts a few seconds of downtime per deploy in exchange for no DB corruption.
  deployment_minimum_healthy_percent = 0
  deployment_maximum_percent         = 100

  network_configuration {
    subnets          = aws_subnet.public[*].id
    security_groups  = [aws_security_group.task.id]
    assign_public_ip = true
  }

  load_balancer {
    target_group_arn = aws_lb_target_group.backend.arn
    container_name   = "backend"
    container_port   = 8000
  }

  depends_on = [aws_lb_listener.http, aws_efs_mount_target.data]
}
