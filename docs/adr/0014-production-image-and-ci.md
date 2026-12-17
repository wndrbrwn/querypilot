# ADR 0014: 운영 이미지와 CI

## 배경
Phase 7(배포)을 위해 개발용 이미지(소스 마운트, `--reload`, pytest·ruff 포함)와 분리된 운영 이미지가 필요하다. 동시에 모든 푸시에서 테스트가 자동으로 돌아야 한다.

## 결정
- **CI(GitHub Actions, `.github/workflows/ci.yml`)**: `backend`(postgres:17·redis 서비스 컨테이너, `requirements.lock.txt` 설치, ruff, pytest) / `frontend`(`npm ci`, vitest, build) / `e2e`(compose 스택 + LLM 스텁 + Playwright chromium) / `image`(운영 이미지 빌드 후 스모크). 비밀값은 쓰지 않는다. CI 전용 더미 비밀번호와 결정적 LLM 스텁만 사용한다.
- **운영 이미지(`infra/Dockerfile`, 루트 컨텍스트)**: 3단계 빌드. ① node 로 프론트 빌드(tsc 포함) ② venv 에 `requirements.txt` 만 설치하되 `-c requirements.lock.txt` 로 버전 고정 → 테스트 도구 미포함 ③ `python:3.12-slim` 런타임, 비root(uid 10001), `APP_ENV=production`, `--no-server-header`.
- **프론트는 FastAPI 가 같은 origin 으로 서빙**(`STATIC_DIR`, `app/core/spa.py`). 대안인 nginx 컨테이너나 S3+CloudFront 는 새 구성요소이고, origin 이 갈리면 httpOnly 쿠키(SameSite=Lax)·Origin 기반 CSRF 검사(ADR 0002) 설정을 다시 설계해야 한다. 한 컨테이너·한 origin 이 지금 규모에서 가장 단순하고 보안 모델을 그대로 유지한다.
  - `/api`, `/health` 아래의 없는 경로는 index.html 이 아니라 JSON 404. 정적 루트 밖 파일은 `resolve()` + `is_relative_to` 로 차단(경로 탈출 테스트 포함). index.html 은 `no-cache`.
- **production 에서 `/docs`·`/redoc`·`/openapi.json` 비활성화**(공격 표면 축소).
- **마이그레이션은 기동 시 자동 실행하지 않는다.** 여러 태스크가 동시에 뜰 때 경합하므로 배포 단계에서 1회 실행(`alembic upgrade head`). 로컬 확인용 `infra/docker-compose.prod.yml` 은 `migrate` 1회성 서비스가 끝난 뒤 `app` 을 띄운다.

## 결과
- 로컬 스모크(2026-12-17): `/health`·`/health/db` 200, SPA 경로 200, `/docs` 는 SPA 로 떨어짐(문서 비공개), 로그인 쿠키 `HttpOnly; Secure; SameSite=lax`, 외부 Origin 의 로그인 403, 이미지에 pytest·ruff 없음, 컨테이너 uid 10001. 브라우저로 로그인 → Workspace 화면 확인.
- 이미지 크기 약 650MB(대부분 pandas·numpy·langgraph 의존성).

## 한계
- 개발용 `backend/Dockerfile` 은 여전히 lock 을 쓰지 않는다(개발 편의). 운영·CI 는 lock 기준.
- 신뢰 프록시(ALB) 뒤의 클라이언트 IP 처리(`--proxy-headers`, `--forwarded-allow-ips`)는 AWS 구성을 정할 때 결정한다. 지금은 레이트리밋이 프록시 IP 기준으로 묶일 수 있다.
- 보안 헤더(CSP, `X-Frame-Options` 등)는 아직 없다. CDN/ALB 와 함께 정한다.
- 정적 파일을 Python 이 서빙하므로 대규모 트래픽에는 CDN 이 필요하다.
