resource "aws_db_subnet_group" "main" {
  name       = var.project
  subnet_ids = aws_subnet.private[*].id
}

resource "aws_db_instance" "main" {
  identifier     = var.project
  engine         = "postgres"
  engine_version = "17"
  instance_class = var.db_instance_class

  allocated_storage     = 20
  max_allocated_storage = 50
  storage_type          = "gp3"
  storage_encrypted     = true

  # RDS 가 만드는 DB = 앱 DB. 분석 DB 는 배포 시 app.db.bootstrap 이 만든다.
  db_name  = "querypilot_app"
  username = var.db_username
  # ephemeral 값과 같은 것을 앱 비밀(secrets.tf)에도 쓴다. state 에는 남지 않음
  password_wo         = ephemeral.random_password.db.result
  password_wo_version = var.secrets_version

  db_subnet_group_name   = aws_db_subnet_group.main.name
  vpc_security_group_ids = [aws_security_group.db.id]
  publicly_accessible    = false
  multi_az               = false # 시연 환경 비용 우선(ADR 0016 한계)

  backup_retention_period    = 7
  auto_minor_version_upgrade = true
  # 시연 환경: destroy 한 번으로 정리되도록. 운영이라면 deletion_protection = true, 최종 스냅샷 유지
  deletion_protection = false
  skip_final_snapshot = true

  performance_insights_enabled = false
}
