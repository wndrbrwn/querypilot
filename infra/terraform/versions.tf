# QueryPilot AWS 배포 (ADR 0016). 실행 방법은 docs/deploy-aws.md.
terraform {
  # 1.11+: write-only 인자(password_wo, secret_string_wo)로 비밀번호를 state 에 남기지 않는다
  required_version = ">= 1.11"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.7"
    }
  }

  # state 는 로컬 파일(gitignore). 혼자 쓰는 시연 환경이라 S3 원격 state 는 두지 않는다(ADR 0016 한계).
}

provider "aws" {
  region = var.region

  default_tags {
    tags = {
      Project   = var.project
      ManagedBy = "terraform"
    }
  }
}
