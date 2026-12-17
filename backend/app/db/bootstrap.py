"""배포 시 1회 실행: 분석 DB 가 없으면 만든다 (멱등).

로컬 compose 는 postgres 컨테이너의 init 스크립트가 분석 DB 를 만들지만,
RDS 는 인스턴스 생성 시 DB 를 하나(앱 DB)만 만든다. 마이그레이션 전에 이 모듈을 실행한다:
    python -m app.db.bootstrap && alembic upgrade head
"""

import logging

from psycopg import sql
from sqlalchemy import create_engine

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


def ensure_analytics_database(settings: Settings) -> bool:
    """분석 DB 를 만들었으면 True, 이미 있으면 False."""
    # CREATE DATABASE 는 트랜잭션 안에서 실행할 수 없으므로 AUTOCOMMIT
    engine = create_engine(settings.app_database_url, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as conn:
            raw = conn.connection.driver_connection  # type: ignore[union-attr]
            name = settings.postgres_analytics_db
            if raw.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone():
                return False
            raw.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
            return True
    finally:
        engine.dispose()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    created = ensure_analytics_database(get_settings())
    logger.info("analytics database %s", "created" if created else "already exists")
