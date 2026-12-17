import hashlib
import uuid
from pathlib import PurePosixPath

from sqlalchemy.engine import Engine
from sqlalchemy.exc import DataError, IntegrityError, ProgrammingError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.db.workspace_roles import ensure_workspace_schema
from app.models.data_source import KIND_UPLOAD, DataSource
from app.models.user import User
from app.models.workspace import Workspace
from app.repositories import data_repository
from app.services import analytics_ops, ingest, profiling, tabular, upload_validation, workspace_service
from app.services.data_service import require_writer, schema_name_for

MAX_TABLES_PER_WORKSPACE = 50
MAX_NAME = 100
_DUPLICATE_TABLE = "42P07"


def authorize(db: Session, user: User, workspace_id: uuid.UUID) -> Workspace:
    """본문을 읽기 전에 멤버십과 쓰기 권한부터 확인합니다."""
    ws, role = workspace_service.get_workspace(db, user, workspace_id)
    require_writer(role)
    return ws


def _unique_label(base: str, taken: set[str]) -> str:
    candidate, n = base, 1
    while candidate in taken:
        n += 1
        candidate = f"{base[: MAX_NAME - 6]} ({n})"
    taken.add(candidate)
    return candidate


def _conflict() -> AppError:
    return AppError(409, "UPLOAD_CONFLICT", "같은 이름의 업로드가 동시에 처리되었습니다. 다시 시도해 주세요.")


def import_file(
    db: Session,
    analytics: Engine,
    ws: Workspace,
    user: User,
    filename: str,
    data: bytes,
) -> DataSource:
    display_filename = upload_validation.safe_display_filename(filename)
    kind = upload_validation.detect_kind(display_filename, data)
    parsed = tabular.parse(kind, data)

    taken_physical = data_repository.physical_names(db, ws.id)
    if len(taken_physical) + len(parsed) > MAX_TABLES_PER_WORKSPACE:
        raise AppError(
            409, "TABLE_LIMIT_REACHED", f"Workspace당 테이블은 최대 {MAX_TABLES_PER_WORKSPACE}개입니다."
        )

    stem = PurePosixPath(display_filename).stem or "table"
    taken_display: set[str] = set()
    prepared: list[ingest.PreparedTable] = []
    for p in parsed:
        label = stem if (kind == "csv" or len(parsed) == 1) else f"{stem}_{p.name}"
        display = _unique_label(label[:MAX_NAME], taken_display)
        physical = ingest.unique_identifier(ingest.sanitize_identifier(display, "table"), taken_physical)
        prepared.append(ingest.prepare_table(p, display, physical))

    source_name = _unique_label(display_filename[:MAX_NAME], data_repository.source_names(db, ws.id))
    schema = schema_name_for(ws.id)
    physical_names = [t.physical_name for t in prepared]

    try:
        with analytics.begin() as conn:
            ensure_workspace_schema(conn, schema, get_settings())  # schema + Workspace 롤(ADR 0017)
            for table in prepared:
                ingest.create_and_insert(conn, schema, table)
            profiles = profiling.profile_tables(conn, schema, physical_names)
    except ProgrammingError as e:
        if getattr(e.orig, "sqlstate", None) == _DUPLICATE_TABLE:
            raise _conflict() from None
        raise
    except DataError:
        raise AppError(422, "LOAD_FAILED", "데이터를 적재할 수 없습니다. 값 형식을 확인해 주세요.") from None

    # 값 기반 민감정보 탐지(이메일/전화번호/주민등록번호 형태)
    sensitive = {(t.physical_name, c.name) for t in prepared for c in t.columns if c.sensitive_by_value}
    for tp in profiles:
        for col in tp.columns:
            if (tp.name, col.name) in sensitive:
                col.is_sensitive = True

    display_names = {t.physical_name: t.display_name for t in prepared}
    try:
        source = data_repository.create_source(
            db, ws.id, source_name, KIND_UPLOAD, schema, profiles, display_names
        )
        data_repository.create_upload(
            db,
            ws.id,
            source.id,
            user.id,
            display_filename,
            len(data),
            hashlib.sha256(data).hexdigest(),
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        analytics_ops.drop_tables(analytics, schema, physical_names)
        raise _conflict() from None
    except Exception:
        db.rollback()
        analytics_ops.drop_tables(analytics, schema, physical_names)
        raise
    return source
