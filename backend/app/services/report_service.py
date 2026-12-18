"""보고서: 분석 기록 묶음. 본문은 내보낼 때마다 결정적으로 조립한다(LLM 호출 없음, 결과 미저장)."""

import uuid
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.agent_run import RUN_SUCCESS, AgentRun
from app.models.dashboard import Report, ReportItem
from app.models.user import User
from app.services import analysis_service, workspace_service
from app.services.data_service import require_writer
from app.services.report_render import ROW_LIMIT, ReportDoc, Section, render_html, render_md
from app.services.schema_context import mask_rows, sensitive_columns

MAX_ITEMS = 20
MAX_REPORTS = 200
ReportFormat = Literal["md", "html"]


def create(db: Session, user: User, workspace_id: uuid.UUID, title: str, analysis_ids: list[uuid.UUID]) -> Report:
    ws, role = workspace_service.get_workspace(db, user, workspace_id)
    require_writer(role)
    ids = list(dict.fromkeys(analysis_ids))  # 중복 제거, 순서 유지
    if not ids or len(ids) > MAX_ITEMS:
        raise AppError(422, "INVALID_REPORT_ITEMS", f"분석은 1~{MAX_ITEMS}개를 선택해 주세요.")
    count = db.scalar(select(func.count()).select_from(Report).where(Report.workspace_id == ws.id))
    if (count or 0) >= MAX_REPORTS:
        raise AppError(409, "REPORT_LIMIT_REACHED", "보고서 개수 한도에 도달했습니다.")
    runs = []
    for rid in ids:
        run = analysis_service.get_analysis(db, user, workspace_id, rid)  # 타 Workspace 는 404
        if run.status != RUN_SUCCESS or not run.sql:
            raise AppError(409, "NO_RESULT", "결과가 있는 분석만 포함할 수 있습니다.")
        runs.append(run)
    report = Report(workspace_id=ws.id, created_by=user.id, title=title)
    report.items = [ReportItem(agent_run_id=r.id, position=i) for i, r in enumerate(runs, 1)]
    db.add(report)
    db.commit()
    return report


def list_all(db: Session, user: User, workspace_id: uuid.UUID) -> list[Report]:
    ws, _ = workspace_service.get_workspace(db, user, workspace_id)
    return list(db.scalars(select(Report).where(Report.workspace_id == ws.id).order_by(Report.created_at.desc())))


def get(db: Session, user: User, workspace_id: uuid.UUID, report_id: uuid.UUID) -> Report:
    ws, _ = workspace_service.get_workspace(db, user, workspace_id)
    r = db.scalar(select(Report).where(Report.id == report_id, Report.workspace_id == ws.id))
    if r is None:
        raise AppError(404, "REPORT_NOT_FOUND", "보고서를 찾을 수 없습니다.")
    return r


def delete(db: Session, user: User, workspace_id: uuid.UUID, report_id: uuid.UUID) -> None:
    _, role = workspace_service.get_workspace(db, user, workspace_id)
    require_writer(role)
    db.delete(get(db, user, workspace_id, report_id))
    db.commit()


def runs_of(db: Session, report: Report) -> list[AgentRun]:
    by_id = {
        r.id: r for r in db.scalars(select(AgentRun).where(AgentRun.id.in_([i.agent_run_id for i in report.items])))
    }
    return [by_id[i.agent_run_id] for i in report.items if i.agent_run_id in by_id]


def build_doc(db: Session, reader: Engine, user: User, workspace_id: uuid.UUID, report: Report) -> ReportDoc:
    sensitive = sensitive_columns(db, workspace_id)
    sections = []
    for run in runs_of(db, report):
        try:  # 한 분석이 실패해도(예: 데이터 소스 삭제) 보고서 전체는 만든다
            _, o = analysis_service.rerun(db, reader, user, workspace_id, run.id)
            sections.append(Section(
                run.question, o.executed_sql, run.insight, o.columns,
                mask_rows(o.columns, o.rows, sensitive, ROW_LIMIT, cell_chars=200),
                len(o.rows), o.truncated, None,
            ))  # fmt: skip
        except AppError as e:
            sections.append(Section(run.question, run.sql, run.insight, [], [], 0, False, e.code))
    return ReportDoc(report.title, report.created_at, sections)


def export(
    db: Session, reader: Engine, user: User, workspace_id: uuid.UUID, report_id: uuid.UUID, fmt: ReportFormat
) -> tuple[str, str, Report]:
    report = get(db, user, workspace_id, report_id)
    doc = build_doc(db, reader, user, workspace_id, report)
    if fmt == "md":
        return render_md(doc), "text/markdown; charset=utf-8", report
    return render_html(doc), "text/html; charset=utf-8", report
