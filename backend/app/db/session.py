"""DB 엔진. 앱 DB와 분석 DB는 연결을 완전히 분리합니다."""

import logging
from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

logger = logging.getLogger(__name__)


@lru_cache
def get_app_engine() -> Engine:
    return create_engine(get_settings().app_database_url, pool_pre_ping=True)


@lru_cache
def get_analytics_engine() -> Engine:
    # TODO(Phase 3): 읽기 전용 롤(query_reader)로 교체합니다.
    return create_engine(get_settings().analytics_database_url, pool_pre_ping=True)


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_app_engine(), expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """FastAPI 의존성: 요청당 앱 DB 세션 1개."""
    db = get_session_factory()()
    try:
        yield db
    finally:
        db.close()


def check_connection(engine: Engine) -> bool:
    """연결 가능 여부만 반환합니다. 상세 오류는 서버 로그에만 남깁니다."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception:
        logger.warning("database connection check failed", exc_info=True)
        return False
