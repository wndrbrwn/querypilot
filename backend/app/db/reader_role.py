"""AI가 생성한 SQL을 실행하는 읽기 전용 롤(query_reader) 준비.

앱 기동 시 멱등으로 실행합니다 (몇 번을 실행해도 같은 상태). 이 롤은
- 분석 DB에만 접속할 수 있고 (앱 DB의 users 등에는 CONNECT 자체가 없음),
- 쓰기·DDL 권한이 전혀 없으며 (default_transaction_read_only 도 켜 둠),
- Workspace schema(ws_<hex>)의 테이블 SELECT 만 가능합니다.

SQL 검증기가 뚫려도 DB 권한이 마지막 방어선이 되도록 하는 것이 목적입니다.
식별자·비밀번호는 psycopg.sql 로 조합해 따옴표 처리를 라이브러리에 맡깁니다.
"""

import logging
import re

from psycopg import sql
from sqlalchemy.engine import Connection, Engine

from app.core.config import Settings

logger = logging.getLogger(__name__)

_WS_SCHEMA_RE = re.compile(r"ws_[0-9a-f]{32}")


def _execute(conn: Connection, query: sql.Composable) -> None:
    conn.connection.driver_connection.execute(query)  # type: ignore[union-attr]


def _fetch_all(conn: Connection, query: str, params: tuple = ()) -> list[tuple]:
    cur = conn.connection.driver_connection.execute(query, params)  # type: ignore[union-attr]
    return cur.fetchall()


def ensure_query_reader(owner_engine: Engine, settings: Settings) -> None:
    """owner_engine: 분석 DB 소유자(= Workspace schema 를 만드는 계정) 연결."""
    role = sql.Identifier(settings.query_reader_user)
    owner = sql.Identifier(settings.postgres_user)
    analytics_db = sql.Identifier(settings.postgres_analytics_db)
    app_db = sql.Identifier(settings.postgres_app_db)
    password = sql.Literal(settings.query_reader_password.get_secret_value())

    with owner_engine.begin() as conn:
        exists = _fetch_all(
            conn, "SELECT 1 FROM pg_roles WHERE rolname = %s", (settings.query_reader_user,)
        )
        if not exists:
            _execute(conn, sql.SQL("CREATE ROLE {} LOGIN").format(role))
        # 비밀번호 갱신과 권한 제한을 매번 다시 적용합니다.
        _execute(
            conn,
            sql.SQL(
                "ALTER ROLE {} WITH LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB NOCREATEROLE "
                "NOREPLICATION NOBYPASSRLS NOINHERIT"
            ).format(role, password),
        )
        # 롤 단위 기본값: 연결 옵션이 빠져도 읽기 전용·시간 제한이 유지됩니다.
        _execute(
            conn,
            sql.SQL("ALTER ROLE {} IN DATABASE {} SET default_transaction_read_only = on").format(
                role, analytics_db
            ),
        )
        _execute(
            conn,
            sql.SQL("ALTER ROLE {} IN DATABASE {} SET statement_timeout = {}").format(
                role, analytics_db, sql.Literal(f"{settings.query_timeout_ms}ms")
            ),
        )

        # 접속 범위: 분석 DB만. (PUBLIC 의 기본 CONNECT 를 회수해 앱 DB 접속을 막는다)
        _execute(conn, sql.SQL("REVOKE CONNECT ON DATABASE {} FROM PUBLIC").format(app_db))
        _execute(conn, sql.SQL("REVOKE CONNECT ON DATABASE {} FROM PUBLIC").format(analytics_db))
        _execute(conn, sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(analytics_db, role))
        _execute(conn, sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(analytics_db, owner))

        # public schema 에서 객체 생성 금지 (PG 15 미만 기본값 대비)
        _execute(conn, sql.SQL("REVOKE CREATE ON SCHEMA public FROM PUBLIC"))

        # 앞으로 만들어질 Workspace schema/테이블에 자동으로 SELECT 만 부여
        _execute(
            conn,
            sql.SQL("ALTER DEFAULT PRIVILEGES FOR ROLE {} GRANT USAGE ON SCHEMAS TO {}").format(
                owner, role
            ),
        )
        _execute(
            conn,
            sql.SQL("ALTER DEFAULT PRIVILEGES FOR ROLE {} GRANT SELECT ON TABLES TO {}").format(
                owner, role
            ),
        )

        # 이미 존재하는 Workspace schema 에도 동일하게 적용
        for (schema,) in _fetch_all(conn, "SELECT nspname FROM pg_namespace"):
            if _WS_SCHEMA_RE.fullmatch(schema):
                ident = sql.Identifier(schema)
                _execute(conn, sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(ident, role))
                _execute(
                    conn,
                    sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA {} TO {}").format(ident, role),
                )
    logger.info("query reader role ensured")
