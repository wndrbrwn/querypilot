# AWS 배포 절차 (ADR 0016)

> 비용이 발생한다(상시 월 ~$55~60 추정). 시연이 끝나면 아래 "끄기/정리" 를 실행한다.

## 0. 준비 (1회)
- AWS 계정, 결제 수단, 배포할 IAM 사용자(또는 SSO)의 관리자 권한 자격증명
- 설치: AWS CLI v2, Terraform ≥ 1.11
  ```powershell
  winget install Amazon.AWSCLI
  winget install Hashicorp.Terraform
  aws configure   # 또는 aws configure sso
  ```
- Windows 에서 백신(Avast 등)이 TLS 를 가로채면 `terraform validate` 가 `x509: certificate signed by unknown authority` 로 실패한다(Terraform 과 플러그인 사이의 로컬 연결까지 검사하기 때문). 백신 예외에 terraform 을 넣거나, Docker 로 실행한다(AWS 자격증명 폴더를 읽기 전용으로 마운트):
  ```powershell
  function tf { docker run --rm -it -v "${PWD}:/w" -v "$env:USERPROFILE\.aws:/root/.aws:ro" -w /w hashicorp/terraform:1.11 @args }
  ```
  이 경우 아래 `terraform` 을 `tf` 로 바꿔 실행한다.

## 1. 인프라 생성
```powershell
cd infra/terraform
copy terraform.tfvars.example terraform.tfvars   # 필요 시 값 수정
terraform init
terraform plan -out tfplan
terraform apply tfplan
terraform output
```
- 계정에 GitHub OIDC 공급자가 이미 있으면 `terraform.tfvars` 에 `create_github_oidc_provider = false`.

## 2. LLM 키 넣기 (Terraform·채팅을 거치지 않음)
```powershell
$key = Read-Host -AsSecureString "LLM API key"
$plain = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($key))
aws secretsmanager put-secret-value --secret-id querypilot/llm --secret-string (@{LLM_API_KEY=$plain} | ConvertTo-Json -Compress)
Remove-Variable plain
```

## 3. GitHub 저장소 Variables 설정
`terraform output github_variables` 의 값을 GitHub 저장소 Settings → Secrets and variables → Actions → **Variables** 에 같은 이름으로 넣는다(비밀이 아님). `APP_URL` 에는 `terraform output app_url` 값을 넣는다(스모크 테스트용).
```powershell
gh variable set AWS_REGION --body ap-northeast-2
# ... github_variables 의 각 항목, APP_URL 도 동일하게
```

## 4. 배포
```powershell
gh workflow run deploy.yml --ref main
gh run watch
```
이미지 빌드·푸시 → 마이그레이션 태스크 → 서비스 교체 → `/health` 스모크. 이후 `app_url` 로 접속.

## 끄기 / 켜기 / 정리
```powershell
# 끄기 (ALB·스토리지 비용만 남음. RDS 는 7일 뒤 자동으로 다시 켜진다)
aws ecs update-service --cluster querypilot --service querypilot --desired-count 0
aws rds stop-db-instance --db-instance-identifier querypilot
# 켜기
aws rds start-db-instance --db-instance-identifier querypilot
aws rds wait db-instance-available --db-instance-identifier querypilot
aws ecs update-service --cluster querypilot --service querypilot --desired-count 1
# 완전 정리 (DB 데이터 삭제, 되돌릴 수 없음)
cd infra/terraform; terraform destroy
```

## 문제 해결
- 로그: `aws logs tail /ecs/querypilot --follow`
- 비밀번호 회전: `terraform.tfvars` 에 `secrets_version = 2` → `apply` → 배포 워크플로 재실행(새 비밀을 읽은 태스크로 교체).
