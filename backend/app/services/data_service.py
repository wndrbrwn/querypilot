import logging
import uuid
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError, ProgrammingError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.db.identifiers import quote_ident
from app.db.workspace_roles import ensure_workspace_schema
from app.models.data_source import KIND_SAMPLE, DataSource
from app.models.user import User
from app.models.workspace import ROLE_EDITOR, ROLE_OWNER
from app.repositories import data_repository
from app.services import analytics_ops, profiling, sample_data, workspace_service

logger = logging.getLogger(__name__)

SAMPLE_SOURCE_NAME = "샘플 이커머스"
PREVIEW_TIMEOUT_MS = 5000
_DUPLICATE_TABLE = "42P07"


def schema_name_for(workspace_id: uuid.UUID) -> str:
    return f"ws_{workspace_id.hex}"


def require_writer(role: str) -> None:
    if role not in (ROLE_OWNER, ROLE_EDITOR):
        raise AppError(403, "FORBIDDEN", "이 작업을 수행할 권한이 없습니다.")


def _already_loaded() -> AppError:
    return AppError(409, "SAMPLE_ALREADY_LOADED", "이미 샘플 데이터가 등록되어 있습니다.")


def load_sample(
    db: Session, analytics: Engine, user: User, workspace_id: uuid.UUID
) -> DataSource:
    ws, role = workspace_service.get_workspace(db, user, workspace_id)
    require_writer(role)
    if data_repository.get_source_by_name(db, ws.id, SAMPLE_SOURCE_NAME) is not None:
        raise _already_loaded()

    schema = schema_name_for(ws.id)
    try:
        with analytics.begin() as conn:
            ensure_workspace_schema(conn, schema, get_settings())  # schema + Workspace 롤(ADR 0017)
            sample_data.create_and_load(conn, schema)
            profiles = profiling.profile_tables(conn, schema, sample_data.TABLE_NAMES)
    except ProgrammingError as e:
        if getattr(e.orig, "sqlstate", None) == _DUPLICATE_TABLE:  # 동시 요청 경쟁
            raise _already_loaded() from None
        raise

    try:
        source = data_repository.create_source(
            db, ws.id, SAMPLE_SOURCE_NAME, KIND_SAMPLE, schema, profiles
        )
        db.commit()
    except IntegrityError:  # 다른 요청이 먼저 등록함: 그쪽 테이블은 건드리지 않는다
        db.rollback()
        raise _already_loaded() from None
    except Exception:
        db.rollback()
        sample_data.drop_tables(analytics, schema)  # 메타데이터 없는 고아 테이블 방지
        raise
    return source


def list_data_sources(db: Session, user: User, workspace_id: uuid.UUID) -> list[DataSource]:
    ws, _ = workspace_service.get_workspace(db, user, workspace_id)
    return data_repository.list_sources(db, ws.id)


def delete_data_source(
    db: Session, analytics: Engine, user: User, workspace_id: uuid.UUID, source_id: uuid.UUID
) -> None:
    ws, role = workspace_service.get_workspace(db, user, workspace_id)
    require_writer(role)
    source = data_repository.get_source(db, ws.id, source_id)
    if source is None:
        raise AppError(404, "DATA_SOURCE_NOT_FOUND", "데이터 소스를 찾을 수 없습니다.")
    schema = source.schema_name
    physical = [t.physical_name for t in source.tables]
    db.delete(source)  # 메타데이터를 먼저 지워 화면에서 즉시 사라지게 한다
    db.commit()
    try:
        analytics_ops.drop_tables(analytics, schema, physical)
    except Exception:
        logger.warning("failed to drop analytics tables for %s", schema, exc_info=True)


def _jsonable(value: Any) -> Any:
    return float(value) if isinstance(value, Decimal) else value


def preview_table(
    db: Session,
    analytics: Engine,
    user: User,
    workspace_id: uuid.UUID,
    table_id: uuid.UUID,
    limit: int,
) -> tuple[list[str], list[list[Any]]]:
    ws, _ = workspace_service.get_workspace(db, user, workspace_id)
    found = data_repository.get_table(db, ws.id, table_id)
    if found is None:
        raise AppError(404, "TABLE_NOT_FOUND", "테이블을 찾을 수 없습니다.")
    table, source = found

    target = f"{quote_ident(source.schema_name)}.{quote_ident(table.physical_name)}"
    with analytics.connect() as conn:
        conn.execute(text(f"SET LOCAL statement_timeout = {PREVIEW_TIMEOUT_MS}"))
        result = conn.execute(text(f"SELECT * FROM {target} LIMIT :n"), {"n": limit})
        columns = list(result.keys())
        rows = [[_jsonable(v) for v in row] for row in result.fetchall()]
        conn.rollback()
    return columns, rows
