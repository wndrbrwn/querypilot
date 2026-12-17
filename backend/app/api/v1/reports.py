import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.api.deps import CurrentUser, DbSession
from app.api.v1.analyses import analysis_item
from app.db.session import get_reader_engine
from app.schemas.workspace_assets import ReportCreate, ReportDetail, ReportSummary
from app.services import report_service

router = APIRouter(prefix="/workspaces/{workspace_id}/reports", tags=["reports"])


def _summary(r) -> ReportSummary:
    return ReportSummary(id=str(r.id), title=r.title, item_count=len(r.items), created_at=r.created_at.isoformat())


@router.post("", response_model=ReportSummary, status_code=201)
def create(workspace_id: uuid.UUID, body: ReportCreate, user: CurrentUser, db: DbSession):
    return _summary(report_service.create(db, user, workspace_id, body.title, body.analysis_ids))


@router.get("", response_model=list[ReportSummary])
def list_all(workspace_id: uuid.UUID, user: CurrentUser, db: DbSession):
    return [_summary(r) for r in report_service.list_all(db, user, workspace_id)]


@router.get("/{report_id}", response_model=ReportDetail)
def detail(workspace_id: uuid.UUID, report_id: uuid.UUID, user: CurrentUser, db: DbSession):
    r = report_service.get(db, user, workspace_id, report_id)
    base = _summary(r)
    return ReportDetail(**base.model_dump(), items=[analysis_item(x) for x in report_service.runs_of(db, r)])


@router.delete("/{report_id}", status_code=204)
def delete(workspace_id: uuid.UUID, report_id: uuid.UUID, user: CurrentUser, db: DbSession):
    report_service.delete(db, user, workspace_id, report_id)
    return Response(status_code=204)


@router.get("/{report_id}/export")
def export(
    workspace_id: uuid.UUID,
    report_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    format: Annotated[report_service.ReportFormat, Query()] = "md",
):
    body, media, r = report_service.export(db, get_reader_engine(), user, workspace_id, report_id, format)
    return Response(
        content=body,
        media_type=media,
        headers={
            "Content-Disposition": f'attachment; filename="report-{str(r.id)[:8]}.{format}"',
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'",
            "Cache-Control": "no-store",
        },
    )
