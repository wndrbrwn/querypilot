"""SQL 실행 서비스: 멤버십 확인 → 검증 → 실행 → 기록.

검증(validate_step)과 실행(execute_step)을 분리해 LangGraph 노드가 각각 호출합니다.
거부·실패·타임아웃도 모두 query_runs 에 남깁니다.
"""

import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import delete
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.models.query_run import (
    STATUS_ERROR,
    STATUS_REJECTED,
    STATUS_SUCCESS,
    STATUS_TIMEOUT,
    QueryRun,
)
from app.models.user import User
from app.repositories import data_repository
from app.services import sql_executor, workspace_service
from app.services.data_service import schema_name_for
from app.services.sql_validator import (
    SchemaPolicy,
    SqlValidationError,
    ValidatedSql,
    validate_sql,
)


@dataclass(frozen=True)
class QueryOutcome:
    run_id: uuid.UUID
    columns: list[str]
    rows: list[list[Any]]
    truncated: bool
    executed_sql: str
    duration_ms: int
    hit_limit: bool = False  # LIMIT 만큼 꽉 찬 결과(상위 N 등): 전체가 아닐 수 있음


def build_policy(db: Session, workspace_id: uuid.UUID) -> SchemaPolicy:
    """Workspace 에 등록된 데이터 소스의 테이블·컬럼만 허용 목록이 됩니다."""
    tables: dict[str, dict[str, str]] = {}
    for source in data_repository.list_sources(db, workspace_id):
        for table in source.tables:
            tables[table.physical_name] = {c.name: c.data_type for c in table.columns}
    return SchemaPolicy(schema=schema_name_for(workspace_id), tables=tables)


def _record(
    db: Session,
    *,
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
    question: str | None,
    submitted_sql: str,
    status: str,
    started: float,
    validated: ValidatedSql | None = None,
    error_code: str | None = None,
    error_message: str | None = None,
    row_count: int | None = None,
    truncated: bool = False,
) -> QueryRun:
    run = QueryRun(
        workspace_id=workspace_id,
        user_id=user_id,
        question=question,
        submitted_sql=submitted_sql,
        executed_sql=validated.sql if validated else None,
        status=status,
        error_code=error_code,
        error_message=(error_message or "")[:300] or None,
        row_count=row_count,
        truncated=truncated,
        duration_ms=int((time.perf_counter() - started) * 1000),
    )
    db.add(run)
    db.commit()
    return run


def validate_step(db: Session, ws_id: uuid.UUID, user: User, sql: str, question: str | None = None) -> ValidatedSql:
    """검증만 수행. 거부되면 query_runs 에 기록하고 AppError(422)."""
    started = time.perf_counter()
    try:
        return validate_sql(sql, build_policy(db, ws_id), get_settings().query_max_rows)
    except SqlValidationError as e:
        _record(
            db, workspace_id=ws_id, user_id=user.id, question=question, submitted_sql=sql,
            status=STATUS_REJECTED, started=started, error_code=e.code, error_message=e.message,
        )  # fmt: skip
        raise AppError(422, e.code, e.message) from None


def execute_step(
    db: Session,
    reader: Engine,
    ws_id: uuid.UUID,
    user: User,
    sql: str,
    validated: ValidatedSql,
    question: str | None = None,
) -> QueryOutcome:
    """검증을 통과한 SQL 을 읽기 전용 엔진으로 실행하고 기록."""
    settings = get_settings()
    started = time.perf_counter()
    common = dict(workspace_id=ws_id, user_id=user.id, question=question, submitted_sql=sql)
    try:
        result = sql_executor.execute(
            reader,
            validated,
            settings.query_max_rows,
            settings.query_timeout_ms,
            schema=schema_name_for(ws_id),
            max_bytes=settings.query_max_result_bytes,
        )
    except sql_executor.SqlExecutionError as e:
        _record(
            db, **common, status=STATUS_TIMEOUT if e.timed_out else STATUS_ERROR, started=started,
            validated=validated, error_code=e.code, error_message=e.detail or e.message,
        )  # fmt: skip
        raise AppError(504 if e.timed_out else 400, e.code, e.message) from None

    run = _record(
        db, **common, status=STATUS_SUCCESS, started=started, validated=validated,
        row_count=len(result.rows), truncated=result.truncated,
    )  # fmt: skip
    return QueryOutcome(
        run_id=run.id,
        columns=result.columns,
        rows=result.rows,
        truncated=result.truncated,
        executed_sql=validated.sql,
        duration_ms=result.duration_ms,
        hit_limit=result.truncated or len(result.rows) >= validated.limit,
    )


def run_sql(
    db: Session,
    reader: Engine,
    user: User,
    workspace_id: uuid.UUID,
    sql: str,
    question: str | None = None,
) -> QueryOutcome:
    ws, _ = workspace_service.get_workspace(db, user, workspace_id)  # 비멤버는 404
    validated = validate_step(db, ws.id, user, sql, question)
    return execute_step(db, reader, ws.id, user, sql, validated, question)


def purge_old_query_runs(db: Session, retention_days: int, now: datetime | None = None) -> int:
    """보관 기간이 지난 실행 기록(SQL 원문 포함)을 지운다. 0 이면 아무것도 지우지 않는다(무기한 보관).

    `agent_runs.query_run_id` 는 ON DELETE SET NULL 이라 분석 기록(질문·SQL·재실행)은 남는다.
    지우는 것은 거부된 시도까지 포함한 감사용 원문 기록뿐이다(architecture-review R12).
    """
    if retention_days <= 0:
        return 0
    cutoff = (now or datetime.now(UTC)) - timedelta(days=retention_days)
    result = db.execute(delete(QueryRun).where(QueryRun.created_at < cutoff))
    db.commit()
    return result.rowcount or 0
