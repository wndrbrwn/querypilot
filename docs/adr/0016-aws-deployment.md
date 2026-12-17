# ADR 0016: AWS 배포 구성 (Terraform, CloudFront + ECS Fargate + RDS)

## 배경
Phase 7. 운영 이미지(ADR 0014)를 AWS 에 올린다. 포트폴리오 시연용 단일 환경이며, 비용을 낮게 유지하고 `destroy` 한 번으로 정리할 수 있어야 한다. 사용자가 배포 진행을 승인했다(2026-12-18). IaC 도구는 제안대로 Terraform.

## 결정
- **IaC: Terraform** (`infra/terraform/`). 대안 CDK 대비: CloudFormation 종속 없음, `plan` 으로 변경 사항을 먼저 확인, 업계 표준. state 는 로컬 파일(gitignore).
- **경로**: 브라우저 → **CloudFront**(HTTPS 종료, `*.cloudfront.net` 기본 인증서) → **VPC 오리진** → **내부 ALB**(프라이빗 서브넷) → **ECS Fargate** 태스크 1개 → **RDS PostgreSQL 17**(db.t4g.micro, 프라이빗 서브넷, 암호화, `sslmode=require`).
  - 도메인·ACM 인증서 없이 HTTPS 를 얻는다(운영 쿠키는 `Secure`). VPC 오리진이라 ALB 가 인터넷에 공개되지 않고 엣지→ALB 구간이 공용 인터넷을 지나지 않는다. ALB 보안 그룹은 CloudFront 관리 프리픽스 리스트만 허용.
  - CloudFront 캐시는 끔(Managed-CachingDisabled), 쿠키·쿼리·헤더 전달 → 인증 응답이 캐시되는 사고를 원천 차단.
- **NAT 게이트웨이 없음**(월 $30+ 절감): 태스크는 퍼블릭 서브넷에서 퍼블릭 IP 로 외부(LLM API, ECR, Secrets Manager)에 나간다. 인바운드는 보안 그룹이 ALB 의 8000 포트만 허용. RDS·ALB 는 인터넷 경로가 없는 서브넷.
- **Redis 는 태스크 내 사이드카**(ElastiCache 대신, 월 ~$15 절감). 레이트리밋 카운터 전용이고 휘발성이며(ADR 0010) 장애 시 fail-open 이라 `essential=false`. `127.0.0.1` 에만 바인딩. 이미지는 Docker Hub 레이트리밋을 피해 ECR Public 미러.
- **비밀값**: DB·JWT·query_reader 비밀번호는 `ephemeral random_password` 로 만들어 write-only 인자(`password_wo`, `secret_string_wo`)로만 RDS·Secrets Manager 에 쓴다 → **Terraform state·plan 에 평문이 남지 않는다**(Terraform ≥ 1.11). 태스크에는 Secrets Manager JSON 키 단위로 주입. LLM 키는 사용자가 `aws secretsmanager put-secret-value` 로 직접 넣고 Terraform 은 `ignore_changes`. 회전은 `secrets_version` 증가 + 재배포.
- **배포 파이프라인**: `.github/workflows/deploy.yml`, **수동 실행만**(비용·운영 영향). GitHub OIDC → IAM 역할(`repo:<owner>/<repo>:ref:refs/heads/main` 만 신뢰), 저장소에 AWS 키를 두지 않는다. 순서: 이미지 빌드·ECR 푸시(커밋 SHA, 태그 불변) → Terraform 이 만든 최신 태스크 정의에서 이미지만 바꿔 등록 → 1회성 태스크로 `python -m app.db.bootstrap && alembic upgrade head` → 서비스 교체(서킷 브레이커 롤백) → `/health` 스모크.
  - 역할 권한은 이 ECR 저장소 푸시, 이 서비스 갱신, 이 패밀리 RunTask, 실행 역할 PassRole 로 제한. `RegisterTaskDefinition`·`DescribeTaskDefinition` 은 리소스 제한을 지원하지 않아 `*`.
  - Terraform 은 설정(환경변수·비밀 참조)을, 워크플로는 이미지를 소유한다(서비스의 `task_definition`·`desired_count` 는 `ignore_changes`).
- **분석 DB 생성**: RDS 는 DB 를 하나만 만든다. `app/db/bootstrap.py`(멱등)가 마이그레이션 전에 분석 DB 를 만든다. `query_reader` 롤은 기존대로 앱 기동 시 생성(RDS 마스터 유저는 CREATEROLE 보유).
- **프록시 신뢰**(ADR 0015): `FORWARDED_ALLOW_IPS` = VPC CIDR + CloudFront IP 대역(`aws_ip_ranges`). uvicorn 은 오른쪽부터 신뢰 대상이 아닌 첫 IP 를 클라이언트로 보므로, 사용자가 보낸 위조 `X-Forwarded-For` 항목(왼쪽)은 무시된다.
- **기타**: 공개 시연이라 `LLM_DAILY_TOKEN_LIMIT` 기본 100,000(개발 300,000). 로그 CloudWatch 14일. Container Insights·Performance Insights 끔.

## 예상 비용 (서울 리전, 추정 — AWS 가격 계산기로 확인 필요)
상시: ALB ~$18, Fargate 0.5 vCPU/1GB ~$18, RDS t4g.micro + 20GB ~$16, 퍼블릭 IPv4 ~$4, Secrets Manager $0.8, CloudFront·ECR·로그 소액 → **월 ~$55~60**. 시연 외에는 서비스 `desired-count 0` + RDS 중지로 ALB·스토리지 정도만 남고(~$20), `terraform destroy` 하면 0.

## 한계
- 단일 AZ RDS, 태스크 1개: 가용성보다 비용 우선. 태스크를 늘리면 레이트리밋 카운터가 태스크별로 나뉜다(사이드카) → 그때 ElastiCache 로 교체(`REDIS_HOST` 만 변경, TLS 설정 추가 필요).
- state 가 로컬 파일이라 혼자만 운영 가능. 비밀 평문은 없지만 리소스 정보가 들어 있으므로 커밋 금지(gitignore).
- CloudFront 오리진 응답 대기 최대 60초. 질문 API 가 재시도로 60초를 넘기면 504.
- `sslmode=require` 는 암호화만 보장하고 서버 인증서는 검증하지 않는다(verify-full 은 RDS CA 번들을 이미지에 넣어야 함).
- WAF 없음(레이트리밋·토큰 상한이 앱 수준 방어). 커스텀 도메인 없음.
- 첫 `apply` 가 RDS 생성 도중 실패하면 비밀과 RDS 비밀번호가 어긋날 수 있다 → `secrets_version` 을 올려 다시 `apply`.
- CloudFront IP 대역이 바뀌면 `plan` 에 태스크 정의 변경이 나타난다(다음 배포에 반영).
