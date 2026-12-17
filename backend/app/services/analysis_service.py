"""분석 기록(agent_runs) 조회·즐겨찾기·결과 재실행·내보내기.

결과 데이터는 저장하지 않는다(민감 데이터 적재 방지). 저장된 SQL 을 검증기와 읽기 전용 롤을 거쳐
다시 실행하므로 그 사이 권한·스키마가 바뀌었으면 정상적으로 거부된다.
"""

import csv
import io
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from openpyxl import Workbook
from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.agent_run import RUN_RUNNING, AgentRun
from app.models.user import User
from app.services import query_service, workspace_service
from app.services.data_service import require_writer
from app.services.ingest import neutralize_formula

ExportFormat = Literal["csv", "xlsx"]


def json_safe(v: Any) -> Any:
    """Decimal 은 JSON 에서 문자열이 되므로 차트·표용 숫자로 바꾼다."""
    if isinstance(v, Decimal):
        return float(v) if v.is_finite() else None
    return v


def json_safe_rows(rows: list[list[Any]]) -> list[list[Any]]:
    return [[json_safe(v) for v in r] for r in rows]


def _not_found() -> AppError:
    return AppError(404, "ANALYSIS_NOT_FOUND", "분석 기록을 찾을 수 없습니다.")


def list_analyses(
    db: Session, user: User, workspace_id: uuid.UUID, favorite_only: bool, limit: int, offset: int
) -> tuple[list[AgentRun], int]:
    ws, _ = workspace_service.get_workspace(db, user, workspace_id)
    cond = [AgentRun.workspace_id == ws.id, AgentRun.status != RUN_RUNNING]
    if favorite_only:
        cond.append(AgentRun.is_favorite.is_(True))
    total = db.scalar(select(func.count()).select_from(AgentRun).where(*cond)) or 0
    items = db.scalars(
        select(AgentRun).where(*cond).order_by(AgentRun.created_at.desc(), AgentRun.id).limit(limit).offset(offset)
    )
    return list(items), total


def get_analysis(db: Session, user: User, workspace_id: uuid.UUID, run_id: uuid.UUID) -> AgentRun:
    ws, _ = workspace_service.get_workspace(db, user, workspace_id)
    run = db.scalar(select(AgentRun).where(AgentRun.id == run_id, AgentRun.workspace_id == ws.id))
    if run is None:  # 다른 Workspace 의 기록 id 도 같은 404
        raise _not_found()
    return run


def set_favorite(
    db: Session, user: User, workspace_id: uuid.UUID, run_id: uuid.UUID, value: bool
) -> AgentRun:
    _, role = workspace_service.get_workspace(db, user, workspace_id)
    require_writer(role)
    run = get_analysis(db, user, workspace_id, run_id)
    run.is_favorite = value
    db.commit()
    return run


def rerun(
    db: Session, reader: Engine, user: User, workspace_id: uuid.UUID, run_id: uuid.UUID
) -> tuple[AgentRun, query_service.QueryOutcome]:
    run = get_analysis(db, user, workspace_id, run_id)
    if not run.sql:
        raise AppError(409, "NO_RESULT", "저장된 SQL 이 없는 분석입니다.")
    return run, query_service.run_sql(db, reader, user, workspace_id, run.sql, question=run.question)


def _cell(v: Any, *, xlsx: bool) -> Any:
    if v is None or isinstance(v, bool | int | float | Decimal):
        return v
    if isinstance(v, datetime):
        return v.replace(tzinfo=None) if xlsx else v.isoformat()
    if isinstance(v, date):
        return v if xlsx else v.isoformat()
    return neutralize_formula(str(v))  # 수식 주입 완화 (문자열·기타 타입 모두)


def build_export(columns: list[str], rows: list[list[Any]], fmt: ExportFormat) -> tuple[bytes, str]:
    header = [neutralize_formula(c) for c in columns]
    if fmt == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(header)
        for r in rows:
            w.writerow(["" if v is None else _cell(v, xlsx=False) for v in r])
        return buf.getvalue().encode("utf-8-sig"), "text/csv; charset=utf-8"  # BOM: 엑셀 한글
    wb = Workbook(write_only=True)
    ws = wb.create_sheet("result")
    ws.append(header)
    for r in rows:
        ws.append([_cell(v, xlsx=True) for v in r])
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
