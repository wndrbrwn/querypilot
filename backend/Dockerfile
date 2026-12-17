# 개발용 이미지(소스 마운트·--reload). 운영 이미지는 infra/Dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt requirements-dev.txt requirements.lock.txt ./
# 버전은 lock 으로 고정(-c): CI·운영 이미지와 같은 버전을 쓴다
RUN pip install --no-cache-dir -r requirements.txt -r requirements-dev.txt -c requirements.lock.txt

# 권한이 최소화된 일반 사용자로 실행
RUN useradd --create-home appuser
USER appuser

COPY --chown=appuser:appuser . .

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
