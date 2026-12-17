# 비밀값은 ephemeral random_password 로 만들고 write-only 인자(*_wo)로만 쓴다
# → terraform.tfstate·plan 파일에 평문이 남지 않는다. 값이 바뀌는 것은 secrets_version 을 올렸을 때뿐.

ephemeral "random_password" "db" {
  length  = 32
  special = false # URL·셸 이스케이프 문제 회피. 길이로 강도 확보
}

ephemeral "random_password" "jwt" {
  length  = 48
  special = false
}

ephemeral "random_password" "reader" {
  length  = 32
  special = false
}

# 앱이 쓰는 생성 비밀(JSON 키 단위로 ECS 태스크에 주입)
resource "aws_secretsmanager_secret" "app" {
  name                    = "${var.project}/app"
  description             = "QueryPilot generated secrets (DB, JWT, query_reader)"
  recovery_window_in_days = 0 # destroy 후 같은 이름으로 재생성 가능하도록(시연 환경)
}

resource "aws_secretsmanager_secret_version" "app" {
  secret_id = aws_secretsmanager_secret.app.id
  secret_string_wo = jsonencode({
    POSTGRES_PASSWORD     = ephemeral.random_password.db.result
    JWT_SECRET_KEY        = ephemeral.random_password.jwt.result
    QUERY_READER_PASSWORD = ephemeral.random_password.reader.result
  })
  secret_string_wo_version = var.secrets_version
}

# LLM 키는 사용자가 직접 넣는다(Terraform·state·채팅을 거치지 않음):
#   aws secretsmanager put-secret-value --secret-id querypilot/llm --secret-string '{"LLM_API_KEY":"..."}'
# 넣기 전에는 빈 값 → 앱은 AI 기능만 503.
resource "aws_secretsmanager_secret" "llm" {
  name                    = "${var.project}/llm"
  description             = "QueryPilot LLM API key (set manually)"
  recovery_window_in_days = 0
}

resource "aws_secretsmanager_secret_version" "llm" {
  secret_id     = aws_secretsmanager_secret.llm.id
  secret_string = jsonencode({ LLM_API_KEY = "" })

  lifecycle {
    ignore_changes = [secret_string] # 수동으로 넣은 키를 Terraform 이 덮어쓰지 않게
  }
}
