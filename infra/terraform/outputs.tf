output "app_url" {
  description = "서비스 주소(HTTPS)"
  value       = "https://${aws_cloudfront_distribution.main.domain_name}"
}

# 아래 값들은 GitHub 저장소 Variables 에 넣는다(비밀 아님). docs/deploy-aws.md 참고
output "github_variables" {
  value = {
    AWS_REGION          = var.region
    AWS_DEPLOY_ROLE_ARN = aws_iam_role.deploy.arn
    ECR_REPOSITORY      = aws_ecr_repository.app.name
    ECS_CLUSTER         = aws_ecs_cluster.main.name
    ECS_SERVICE         = aws_ecs_service.app.name
    ECS_TASK_FAMILY     = aws_ecs_task_definition.app.family
    ECS_SUBNETS         = join(",", aws_subnet.public[*].id)
    ECS_SECURITY_GROUP  = aws_security_group.app.id
  }
}

output "llm_secret_id" {
  description = "LLM 키를 넣을 Secrets Manager 이름"
  value       = aws_secretsmanager_secret.llm.name
}
