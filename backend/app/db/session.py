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
    """분석 DB 소유자 연결. 적재·삭제·미리보기 등 서버가 직접 만든 SQL 전용입니다.
    AI가 생성한 SQL 은 이 엔진으로 실행하지 않습니다 (get_reader_engine 사용)."""
    return create_engine(get_settings().analytics_database_url, pool_pre_ping=True)


@lru_cache
def get_reader_engine() -> Engine:
    """AI 생성 SQL 실행 전용 읽기 전용 엔진 (query_reader 롤).

    연결 옵션은 롤 설정과 별개로 한 번 더 걸어 두는 이중 안전장치입니다.
    search_path 는 시스템 카탈로그만 두어, 스키마가 붙지 않은 이름은 해석되지 않게 합니다.
    """
    s = get_settings()
    options = (
        "-c default_transaction_read_only=on "
        f"-c statement_timeout={s.query_timeout_ms} "
        "-c idle_in_transaction_session_timeout=15000 "
        "-c lock_timeout=2000 "
        "-c search_path=pg_catalog"
    )
    return create_engine(
        s.reader_database_url,
        pool_pre_ping=True,
        pool_size=s.query_pool_size,
        max_overflow=0,
        pool_timeout=5,
        connect_args={"options": options},
    )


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


def release_connection(db: Session) -> None:
    """읽기만 한 트랜잭션을 끝내 앱 DB 연결을 풀에 돌려준다.

    부하 테스트(infra/loadtest)에서 찾은 문제: 동기 엔드포인트는 인증 의존성과 본문이 각각 스레드풀(40)을
    따로 잡는다. 인증에서 연 읽기 트랜잭션이 본문 스레드를 기다리는 동안, 또 LLM 응답(수 초)을 기다리는
    동안 연결이 "idle in transaction" 으로 묶여 동시 60건에서 풀(15)이 고갈돼 500 이 났다.
    쓰기는 단계마다 이미 커밋하므로, 플러시되지 않은 변경이 없을 때만 트랜잭션을 끝낸다.
    """
    if db.in_transaction() and not (db.new or db.dirty or db.deleted):
        db.commit()
