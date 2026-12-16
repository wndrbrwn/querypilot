# QueryPilot

자연어로 질문하면 AI가 SQL을 생성·검증·실행하고 결과를 시각화해 주는 AI 데이터 분석 플랫폼.

> 상태: Phase 1 / 배치 A (프로젝트 뼈대 + 인프라)

## 빠른 시작 (macOS, zsh)

```zsh
cp .env.example .env
sed -i '' "s/change-me/$(openssl rand -hex 16)/" .env   # 임의의 DB 비밀번호 생성
alias qp='docker compose --env-file .env -f infra/docker-compose.yml'
qp up --build -d
curl localhost:8000/health
curl localhost:8000/health/db
qp exec backend pytest
```

중지: `qp down` (데이터까지 삭제: `qp down -v`)

## 구조
`backend/`(FastAPI) · `frontend/`(Phase 1 배치 C) · `infra/`(Docker Compose) · `docs/`(설계 문서, ADR)

## 보안 주의
`.env`는 절대 커밋하지 않습니다. 설계는 `docs/architecture.md`, `docs/security.md`를 참고하세요.
