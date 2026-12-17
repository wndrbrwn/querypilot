# 운영용 이미지 (ADR 0014). 빌드 컨텍스트는 저장소 루트:
#   docker build -f infra/Dockerfile -t querypilot .
# 1) 프론트 정적 빌드  2) 런타임 의존성만 lock 버전으로 설치  3) slim 런타임(비root, 개발 도구 없음)

FROM node:22-alpine AS frontend
WORKDIR /src
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
# 타입 검사 포함 빌드(npm run build = tsc --noEmit && vite build)
RUN npm run build

FROM python:3.12-slim AS deps
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /venv
COPY backend/requirements.txt backend/requirements.lock.txt /tmp/
# requirements.txt(런타임 목록)만 설치하되 버전은 lock 으로 고정한다(-c). pytest·ruff 는 들어가지 않는다.
RUN /venv/bin/pip install -r /tmp/requirements.txt -c /tmp/requirements.lock.txt

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH=/venv/bin:$PATH \
    APP_ENV=production \
    STATIC_DIR=/app/static \
    FORWARDED_ALLOW_IPS=127.0.0.1
RUN useradd --create-home --uid 10001 appuser
WORKDIR /app
COPY --from=deps /venv /venv
COPY backend/alembic.ini ./
COPY backend/alembic ./alembic
COPY backend/app ./app
COPY --from=frontend /src/dist ./static
USER appuser
EXPOSE 8000
# 마이그레이션은 기동 시 자동 실행하지 않는다(여러 태스크 동시 기동 시 경합). 배포 단계에서 1회: alembic upgrade head
# X-Forwarded-For 는 FORWARDED_ALLOW_IPS(쉼표 구분 IP/CIDR)에 있는 프록시가 보낸 것만 믿는다(ADR 0015).
# 기본값 127.0.0.1 = 아무 프록시도 믿지 않음 → 클라이언트가 헤더를 위조해 레이트리밋을 우회할 수 없다.
# AWS ALB 뒤에서는 VPC CIDR(예: 10.0.0.0/16)로 설정해야 실제 사용자 IP 로 레이트리밋이 걸린다.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-server-header", "--proxy-headers"]
