"""검증을 통과한 SQL 을 읽기 전용 엔진으로 실행합니다.

방어선(위에서 아래로): 검증기 → Workspace 롤(자기 schema SELECT 만, ADR 0017) → READ ONLY 트랜잭션 →
statement_timeout → 행 상한(LIMIT + fetchmany). 트랜잭션은 항상 롤백하고 커밋하지 않습니다.
"""

import logging
import time
from dataclasses import dataclass
from typing import Any

import psycopg
from psycopg import sql
from sqlalchemy.engine import Engine
from sqlalchemy.exc import DBAPIError

from app.db.workspace_roles import role_for_schema
from app.services.sql_validator import ValidatedSql

logger = logging.getLogger(__name__)

_QUERY_CANCELED = "57014"  # statement_timeout 초과


class SqlExecutionError(Exception):
    def __init__(self, code: str, message: str, detail: str = "", timed_out: bool = False):
        super().__init__(message)
        self.code = code
        self.message = message  # 사용자에게 보여 줄 수 있는 문구
        self.detail = detail  # 실행 기록·자동 수정용 (사용자 응답에 그대로 싣지 않음)
        self.timed_out = timed_out


def _approx_bytes(columns: list[str], rows: list[list[Any]]) -> int:
    # JSON 응답 크기의 근사치. 정확한 직렬화보다 싸고, 상한 판정에는 충분하다
    total = sum(len(c) for c in columns)
    for r in rows:
        for v in r:
            total += 4 if v is None else len(v) if isinstance(v, str) else len(str(v))
    return total


@dataclass(frozen=True)
class QueryResult:
    columns: list[str]
    rows: list[list[Any]]
    truncated: bool
    duration_ms: int


def execute(
    engine: Engine,
    validated: ValidatedSql,
    max_rows: int,
    timeout_ms: int,
    *,
    schema: str,
    max_bytes: int | None = None,
) -> QueryResult:
    """schema: 이 쿼리를 실행할 Workspace schema. 그 Workspace 롤로 바꿔 실행한다(ADR 0017).
    max_bytes: 결과 크기(문자열 표현 기준 근사치) 상한. 넘으면 RESULT_TOO_LARGE."""
    role = sql.Identifier(role_for_schema(schema))  # 형식이 틀리면 ValueError (실행 전)
    started = time.perf_counter()
    try:
        with engine.connect() as conn:
            # SQLAlchemy 의 exec_driver_sql 은 빈 파라미터를 넘겨 psycopg 가 LIKE '%a%' 의 % 를
            # 플레이스홀더로 해석한다. 파라미터 없이 드라이버 커서로 직접 실행한다.
            dbapi = conn.connection.driver_connection
            try:
                with dbapi.cursor() as cur:  # type: ignore[union-attr]
                    cur.execute("SET TRANSACTION READ ONLY")
                    # 이 트랜잭션 동안만 Workspace 롤: 다른 Workspace schema 는 DB 가 거부한다
                    cur.execute(sql.SQL("SET LOCAL ROLE {}").format(role))
                    cur.execute(f"SET LOCAL statement_timeout = {int(timeout_ms)}")
                    cur.execute(validated.sql)
                    columns = [d.name for d in (cur.description or [])]
                    fetched = cur.fetchmany(max_rows + 1)
            finally:
                conn.rollback()
    except (psycopg.Error, DBAPIError) as e:
        orig = e.orig if isinstance(e, DBAPIError) else e
        sqlstate = getattr(orig, "sqlstate", None)
        diag = getattr(orig, "diag", None)
        detail = (getattr(diag, "message_primary", None) or "")[:300]
        if sqlstate == _QUERY_CANCELED:
            raise SqlExecutionError(
                "QUERY_TIMEOUT",
                f"쿼리가 제한 시간({timeout_ms / 1000:g}초)을 초과했습니다.",
                detail,
                timed_out=True,
            ) from None
        logger.info("sql execution failed sqlstate=%s", sqlstate)
        raise SqlExecutionError("QUERY_FAILED", "쿼리를 실행하지 못했습니다.", detail) from None

    truncated = len(fetched) > max_rows
    rows = [list(r) for r in fetched[:max_rows]]
    if max_bytes is not None and _approx_bytes(columns, rows) > max_bytes:
        raise SqlExecutionError(
            "RESULT_TOO_LARGE",
            "결과가 너무 큽니다. 필요한 열만 고르거나 행 수를 줄여 주세요.",
            f"result exceeds {max_bytes} bytes; select fewer or shorter columns",
        )
    return QueryResult(
        columns=columns,
        rows=rows,
        truncated=truncated,
        duration_ms=int((time.perf_counter() - started) * 1000),
    )
