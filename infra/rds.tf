# RDS Postgres for durable, resumable LangGraph runs. BILLED — gated behind
# var.enable_rds so it is only created on opt-in. The instance sits in the same
# public subnets but is NOT publicly accessible; its security group accepts 5432
# only from the Fargate task SG, so it is reachable solely from the app.
#
# The generated password lives in Secrets Manager and is injected into the task
# as YUNO_PG_PASSWORD (same pattern as the other secrets); host/port/user/db are
# non-secret and injected as plain env vars (see ecs.tf).

resource "random_password" "db" {
  count   = var.enable_rds ? 1 : 0
  length  = 24
  special = false # alnum only — avoids URL-encoding edge cases in the conn string
}

resource "aws_security_group" "rds" {
  count       = var.enable_rds ? 1 : 0
  name        = "${var.project}-rds"
  description = "Postgres from the Fargate tasks only"
  vpc_id      = aws_vpc.main.id

  ingress {
    description     = "Postgres from tasks"
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [aws_security_group.task.id]
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
  tags = { Name = "${var.project}-rds" }
}

resource "aws_db_subnet_group" "main" {
  count      = var.enable_rds ? 1 : 0
  name       = "${var.project}-db"
  subnet_ids = aws_subnet.public[*].id
  tags       = { Name = "${var.project}-db" }
}

resource "aws_db_instance" "main" {
  count                  = var.enable_rds ? 1 : 0
  identifier             = "${var.project}-pg"
  engine                 = "postgres"
  engine_version         = "16"
  instance_class         = var.db_instance_class
  allocated_storage      = var.db_allocated_storage
  db_name                = "yuno"
  username               = "yuno"
  password               = random_password.db[0].result
  db_subnet_group_name   = aws_db_subnet_group.main[0].name
  vpc_security_group_ids = [aws_security_group.rds[0].id]
  publicly_accessible    = false
  multi_az               = false
  storage_encrypted      = true
  skip_final_snapshot    = true
  deletion_protection    = false
  apply_immediately      = true
  tags                   = { Name = "${var.project}-pg" }
}

resource "aws_secretsmanager_secret" "db_password" {
  count = var.enable_rds ? 1 : 0
  name  = "${var.project}/YUNO_PG_PASSWORD"
}

resource "aws_secretsmanager_secret_version" "db_password" {
  count         = var.enable_rds ? 1 : 0
  secret_id     = aws_secretsmanager_secret.db_password[0].id
  secret_string = random_password.db[0].result
}

# Arns the execution role must be able to read: the optional app secrets plus the
# DB password when RDS is enabled. Centralised so the IAM policy stays in sync.
locals {
  app_secret_arns = [for s in aws_secretsmanager_secret.app : s.arn]
  db_secret_arns  = var.enable_rds ? [aws_secretsmanager_secret.db_password[0].arn] : []
  all_secret_arns = concat(local.app_secret_arns, local.db_secret_arns)
}
