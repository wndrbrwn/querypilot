import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from app.api import health
from app.api.v1 import api_router
from app.core.config import get_settings
from app.core.csrf import OriginCheckMiddleware
from app.core.errors import register_error_handlers
from app.core.security_headers import SecurityHeadersMiddleware
from app.core.spa import mount_spa
from app.db.reader_role import ensure_query_reader
from app.db.session import get_analytics_engine, get_session_factory
from app.services import query_service, text_to_sql_service

settings = get_settings()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # 읽기 전용 롤이 준비되지 않으면 AI SQL 을 실행할 수 없으므로 기동을 실패시킵니다(fail closed).
    ensure_query_reader(get_analytics_engine(), settings)
    with get_session_factory()() as db:
        text_to_sql_service.fail_stale_runs(db)
        purged = query_service.purge_old_query_runs(db, settings.query_run_retention_days)
        if purged:
            logger.info("purged %d query_runs older than %d days", purged, settings.query_run_retention_days)
    yield


# 운영에서는 API 문서·스키마를 공개하지 않는다(공격 표면 축소). 개발에서는 gen:api 가 /openapi.json 을 쓴다.
_docs = {} if not settings.is_production else {"docs_url": None, "redoc_url": None, "openapi_url": None}
app = FastAPI(title="QueryPilot API", version="0.1.0", lifespan=lifespan, **_docs)
app.add_middleware(OriginCheckMiddleware, allowed_origins=settings.allowed_origins)
# 나중에 추가한 미들웨어가 바깥쪽: CSRF 403 응답에도 보안 헤더가 붙는다
app.add_middleware(SecurityHeadersMiddleware, hsts=settings.is_production)
register_error_handlers(app)
app.include_router(health.router)
app.include_router(api_router)
if settings.static_dir:
    mount_spa(app, Path(settings.static_dir))
