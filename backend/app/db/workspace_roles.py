"""Workspace 별 DB 롤 (ADR 0017).

AI SQL 은 query_reader 로 접속한 뒤 트랜잭션 안에서 `SET LOCAL ROLE qp_ws_<hex>` 로 해당
Workspace 롤로 바꿔 실행한다. 이 롤은 자기 schema 만 USAGE/SELECT 할 수 있으므로,
검증기의 테이블 허용 목록이 뚫려도 다른 Workspace 의 테이블은 DB 가 permission denied 로 막는다.

- Workspace 롤: NOLOGIN(직접 접속 불가), 자기 schema USAGE + 테이블 SELECT 만.
- query_reader: 각 Workspace 롤의 멤버지만 INHERIT FALSE → SET ROLE 없이는 어떤 schema 도 못 읽는다.
식별자는 정규식으로 형식을 확인한 뒤 psycopg.sql.Identifier 로 조합한다.
"""

import re

from psycopg import sql
from sqlalchemy.engine import Connection

from app.core.config import Settings

WS_SCHEMA_RE = re.compile(r"ws_[0-9a-f]{32}")
ROLE_PREFIX = "qp_"


def role_for_schema(schema: str) -> str:
    if not WS_SCHEMA_RE.fullmatch(schema):
        raise ValueError("invalid workspace schema name")
    return ROLE_PREFIX + schema


def _execute(conn: Connection, query: sql.Composable) -> None:
    conn.connection.driver_connection.execute(query)  # type: ignore[union-attr]


def ensure_workspace_schema(conn: Connection, schema: str, settings: Settings) -> None:
    """schema 와 Workspace 롤을 만들고 권한을 맞춘다(멱등). 분석 DB 소유자 연결에서 호출."""
    s = sql.Identifier(schema)
    role = sql.Identifier(role_for_schema(schema))
    owner = sql.Identifier(settings.postgres_user)
    reader = sql.Identifier(settings.query_reader_user)

    _execute(conn, sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(s))
    # 롤은 클러스터 전역 객체. 동시 요청이 같은 롤을 만들면 둘 중 하나는 중복 오류 → 무시
    _execute(
        conn,
        sql.SQL(
            "DO $$ BEGIN CREATE ROLE {} NOLOGIN NOINHERIT; "
            "EXCEPTION WHEN duplicate_object OR unique_violation THEN NULL; END $$"
        ).format(role),
    )
    _execute(conn, sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(s, role))
    _execute(conn, sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA {} TO {}").format(s, role))
    _execute(
        conn,
        sql.SQL("ALTER DEFAULT PRIVILEGES FOR ROLE {} IN SCHEMA {} GRANT SELECT ON TABLES TO {}").format(
            owner, s, role
        ),
    )
    # 권한은 상속하지 않고(SET ROLE 해야만 적용) 전환만 허용 (PostgreSQL 16+ 문법)
    _execute(conn, sql.SQL("GRANT {} TO {} WITH INHERIT FALSE, SET TRUE").format(role, reader))
    # 이전 버전(모든 schema 를 reader 가 직접 읽던 구조)에서 남은 직접 권한 제거
    _execute(conn, sql.SQL("REVOKE ALL ON ALL TABLES IN SCHEMA {} FROM {}").format(s, reader))
    _execute(conn, sql.SQL("REVOKE ALL ON SCHEMA {} FROM {}").format(s, reader))
