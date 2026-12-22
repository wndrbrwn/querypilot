import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.api.deps import CurrentUser, DbSession
from app.db.session import get_reader_engine
from app.models.agent_run import AgentRun
from app.schemas.chart import ChartSpec
from app.schemas.query import AnalysisItem, AnalysisList, FavoriteRequest, ResultResponse
from app.services import analysis_service, chart_builder

router = APIRouter(prefix="/workspaces/{workspace_id}/analyses", tags=["analyses"])


def analysis_item(r: AgentRun) -> AnalysisItem:
    return AnalysisItem(
        id=str(r.id), question=r.question, status=r.status, intent=r.intent, sql=r.sql,
        row_count=r.row_count, insight=r.insight,
        chart_spec=ChartSpec.model_validate(r.chart_spec) if r.chart_spec else None,
        is_favorite=r.is_favorite, error_code=r.error_code, created_at=r.created_at.isoformat(),
    )  # fmt: skip


@router.get("", response_model=AnalysisList)
def list_analyses(
    workspace_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    favorite: bool = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    items, total = analysis_service.list_analyses(db, user, workspace_id, favorite, limit, offset)
    return AnalysisList(items=[analysis_item(r) for r in items], total=total)


@router.get("/{run_id}", response_model=AnalysisItem)
def get_analysis(workspace_id: uuid.UUID, run_id: uuid.UUID, user: CurrentUser, db: DbSession):
    return analysis_item(analysis_service.get_analysis(db, user, workspace_id, run_id))


@router.patch("/{run_id}", response_model=AnalysisItem)
def update_favorite(
    workspace_id: uuid.UUID, run_id: uuid.UUID, body: FavoriteRequest, user: CurrentUser, db: DbSession
):
    return analysis_item(analysis_service.set_favorite(db, user, workspace_id, run_id, body.is_favorite))


@router.get("/{run_id}/result", response_model=ResultResponse)
def result(workspace_id: uuid.UUID, run_id: uuid.UUID, user: CurrentUser, db: DbSession):
    """저장된 SQL 을 검증·읽기 전용 실행으로 다시 실행해 최신 결과를 돌려줍니다."""
    run, o = analysis_service.rerun(db, get_reader_engine(), user, workspace_id, run_id)
    spec = chart_builder.recommend(o.columns, o.rows, partial=o.hit_limit)
    return ResultResponse(
        columns=o.columns, rows=analysis_service.json_safe_rows(o.rows),
        truncated=o.truncated, duration_ms=o.duration_ms, chart_spec=spec,
    )  # fmt: skip


@router.get("/{run_id}/export")
def export(
    workspace_id: uuid.UUID,
    run_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    format: Annotated[analysis_service.ExportFormat, Query()] = "csv",
):
    run, o = analysis_service.rerun(db, get_reader_engine(), user, workspace_id, run_id)
    data, media = analysis_service.build_export(o.columns, o.rows, format)
    return Response(
        content=data,
        media_type=media,
        headers={
            # 파일명은 서버가 정한 고정 형식 (사용자 입력을 쓰지 않음)
            "Content-Disposition": f'attachment; filename="analysis-{str(run.id)[:8]}.{format}"',
            "X-Truncated": "true" if o.truncated else "false",
            "Cache-Control": "no-store",
        },
    )
