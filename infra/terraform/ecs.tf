resource "aws_cloudwatch_log_group" "app" {
  name              = "/ecs/${var.project}"
  retention_in_days = var.log_retention_days
}

resource "aws_ecs_cluster" "main" {
  name = var.project

  setting {
    name  = "containerInsights"
    value = "disabled" # 비용. 필요 시 enabled
  }
}

# X-Forwarded-For 신뢰 대상(ADR 0015): VPC 안(ALB, CloudFront VPC 오리진 ENI) + CloudFront 대역.
# uvicorn 은 오른쪽부터 신뢰 대상이 아닌 첫 IP 를 클라이언트로 본다 → 사용자가 보낸 위조 XFF 는 무시된다.
data "aws_ip_ranges" "cloudfront" {
  services = ["cloudfront"]
}

locals {
  image          = "${aws_ecr_repository.app.repository_url}:${var.image_tag}"
  public_origin  = "https://${aws_cloudfront_distribution.main.domain_name}"
  forwarded_ips  = join(",", concat([var.vpc_cidr], data.aws_ip_ranges.cloudfront.cidr_blocks))
  app_secret_arn = aws_secretsmanager_secret.app.arn
  llm_secret_arn = aws_secretsmanager_secret.llm.arn
}

resource "aws_ecs_task_definition" "app" {
  family                   = var.project
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = var.task_cpu
  memory                   = var.task_memory
  execution_role_arn       = aws_iam_role.execution.arn
  # task_role 없음: 앱 코드는 AWS API 를 호출하지 않는다(최소 권한)

  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = "X86_64" # CI(ubuntu x86) 빌드 이미지와 일치
  }

  container_definitions = jsonencode([
    {
      name         = "app"
      image        = local.image
      essential    = true
      portMappings = [{ containerPort = 8000, protocol = "tcp" }]
      environment = [
        { name = "POSTGRES_HOST", value = aws_db_instance.main.address },
        { name = "POSTGRES_PORT", value = tostring(aws_db_instance.main.port) },
        { name = "POSTGRES_USER", value = var.db_username },
        { name = "POSTGRES_SSLMODE", value = "require" },
        { name = "ALLOWED_ORIGINS", value = jsonencode([local.public_origin]) },
        { name = "FORWARDED_ALLOW_IPS", value = local.forwarded_ips },
        { name = "REDIS_HOST", value = "127.0.0.1" },
        { name = "LLM_BASE_URL", value = var.llm_base_url },
        { name = "LLM_MODEL", value = var.llm_model },
        { name = "LLM_DAILY_TOKEN_LIMIT", value = tostring(var.llm_daily_token_limit) },
      ]
      secrets = [
        { name = "POSTGRES_PASSWORD", valueFrom = "${local.app_secret_arn}:POSTGRES_PASSWORD::" },
        { name = "JWT_SECRET_KEY", valueFrom = "${local.app_secret_arn}:JWT_SECRET_KEY::" },
        { name = "QUERY_READER_PASSWORD", valueFrom = "${local.app_secret_arn}:QUERY_READER_PASSWORD::" },
        { name = "LLM_API_KEY", valueFrom = "${local.llm_secret_arn}:LLM_API_KEY::" },
      ]
      dependsOn = [{ containerName = "redis", condition = "START" }]
      logConfiguration = {
        logDriver = "awslogs"
        options = {
          awslogs-group         = aws_cloudwatch_log_group.app.name
          awslogs-region        = var.region
          awslogs-stream-prefix = "app"
        }
      }
    },
    {
      # 레이트리밋 카운터 전용 사이드카(ADR 0016). 같은 태스크의 localhost 에만 바인딩, 디스크 저장 없음.
      # 죽어도 앱은 fail-open(ADR 0010)이므로 essential=false.
      name      = "redis"
      image     = "public.ecr.aws/docker/library/redis:7-alpine"
      essential = false
      command = [
        "redis-server", "--bind", "127.0.0.1", "--save", "", "--appendonly", "no",
        "--maxmemory", "64mb", "--maxmemory-policy", "allkeys-lru",
      ]
      memoryReservation = 64
      logConfiguration = {
        logDriver = "awslogs"
        options = {
          awslogs-group         = aws_cloudwatch_log_group.app.name
          awslogs-region        = var.region
          awslogs-stream-prefix = "redis"
        }
      }
    },
  ])
}

resource "aws_ecs_service" "app" {
  name                              = var.project
  cluster                           = aws_ecs_cluster.main.id
  task_definition                   = aws_ecs_task_definition.app.arn
  launch_type                       = "FARGATE"
  desired_count                     = 0 # 첫 이미지·마이그레이션 전에는 0. deploy 워크플로가 1 로 올린다
  health_check_grace_period_seconds = 60

  network_configuration {
    subnets          = aws_subnet.public[*].id
    security_groups  = [aws_security_group.app.id]
    assign_public_ip = true # NAT 없이 외부(LLM·ECR) 접근. 인바운드는 보안 그룹이 ALB 로 제한
  }

  load_balancer {
    target_group_arn = aws_lb_target_group.app.arn
    container_name   = "app"
    container_port   = 8000
  }

  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }

  lifecycle {
    # 이미지·태스크 수는 deploy 워크플로(또는 시연 on/off)가 바꾼다
    ignore_changes = [task_definition, desired_count]
  }

  depends_on = [aws_lb_listener.http]
}
