from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import health
from app.api.v1 import api_router
from app.core.config import get_settings
from app.core.csrf import OriginCheckMiddleware
from app.core.errors import register_error_handlers
from app.db.reader_role import ensure_query_reader
from app.db.session import get_analytics_engine

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # 읽기 전용 롤이 준비되지 않으면 AI SQL 을 실행할 수 없으므로 기동을 실패시킵니다(fail closed).
    ensure_query_reader(get_analytics_engine(), settings)
    yield


app = FastAPI(title="QueryPilot API", version="0.1.0", lifespan=lifespan)
app.add_middleware(OriginCheckMiddleware, allowed_origins=settings.allowed_origins)
register_error_handlers(app)
app.include_router(health.router)
app.include_router(api_router)
