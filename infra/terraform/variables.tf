variable "region" {
  description = "AWS 리전"
  type        = string
  default     = "ap-northeast-2"
}

variable "project" {
  description = "리소스 이름 접두사"
  type        = string
  default     = "querypilot"
}

variable "github_repository" {
  description = "배포 워크플로가 도는 GitHub 저장소(owner/name). OIDC 신뢰 대상"
  type        = string
  default     = "wndrbrwn/querypilot"
}

variable "create_github_oidc_provider" {
  description = "계정에 GitHub OIDC 공급자가 이미 있으면 false"
  type        = bool
  default     = true
}

variable "vpc_cidr" {
  type    = string
  default = "10.20.0.0/16"
}

variable "db_instance_class" {
  type    = string
  default = "db.t4g.micro"
}

variable "db_username" {
  type    = string
  default = "querypilot"
}

variable "secrets_version" {
  description = "올리면 DB·JWT·reader 비밀번호를 새로 생성해 다시 쓴다(회전). 회전 후 서비스 재배포 필요"
  type        = number
  default     = 1
}

variable "task_cpu" {
  type    = number
  default = 512
}

variable "task_memory" {
  type    = number
  default = 1024
}

variable "llm_base_url" {
  description = "OpenAI 호환 API 주소(빈 값 = OpenAI 기본)"
  type        = string
  default     = ""
}

variable "llm_model" {
  type    = string
  default = "gpt-4o-mini"
}

variable "llm_daily_token_limit" {
  description = "사용자당 UTC 하루 토큰 상한(ADR 0012). 공개 시연이라 개발 기본값보다 낮게"
  type        = number
  default     = 100000
}

variable "log_retention_days" {
  type    = number
  default = 14
}

variable "image_tag" {
  description = "Terraform 이 등록하는 태스크 정의의 이미지 태그. 실제 배포 이미지는 deploy 워크플로가 교체한다"
  type        = string
  default     = "bootstrap"
}
