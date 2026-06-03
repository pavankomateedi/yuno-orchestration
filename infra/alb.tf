# Application Load Balancer — terminates HTTP, speaks WebSocket (for the live
# feed), and forwards to the Fargate tasks. CloudFront is the public entry point
# and routes /api/* to this ALB.

resource "aws_lb" "main" {
  name               = "${var.project}-alb"
  internal           = false
  load_balancer_type = "application"
  security_groups    = [aws_security_group.alb.id]
  subnets            = aws_subnet.public[*].id

  # The live-feed WebSocket is idle between runs. The default 60s idle timeout
  # would drop it; raise it so the monitor stays connected. (The app also sends a
  # recent-events replay on reconnect, but we prefer not to drop in the first place.)
  idle_timeout = 3600
}

resource "aws_lb_target_group" "backend" {
  name        = "${var.project}-backend"
  port        = 8000
  protocol    = "HTTP"
  vpc_id      = aws_vpc.main.id
  target_type = "ip"

  health_check {
    path                = "/api/health"
    matcher             = "200"
    interval            = 30
    timeout             = 5
    healthy_threshold   = 2
    unhealthy_threshold = 3
  }

  # WebSocket connections are long-lived; keep them sticky and don't drain early.
  deregistration_delay = 10
}

resource "aws_lb_listener" "http" {
  load_balancer_arn = aws_lb.main.arn
  port              = 80
  protocol          = "HTTP"

  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.backend.arn
  }
}
