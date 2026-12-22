import uuid

from fastapi import APIRouter, Response

from app.api.deps import CurrentUser, DbSession
from app.api.v1.analyses import analysis_item
from app.db.session import get_reader_engine
from app.schemas.query import ResultResponse
from app.schemas.workspace_assets import (
    AddItemRequest,
    DashboardCreate,
    DashboardDetail,
    DashboardItemResponse,
    DashboardSummary,
)
from app.services import analysis_service, chart_builder, dashboard_service

router = APIRouter(prefix="/workspaces/{workspace_id}/dashboards", tags=["dashboards"])


def _summary(d) -> DashboardSummary:
    return DashboardSummary(id=str(d.id), name=d.name, item_count=len(d.items), created_at=d.created_at.isoformat())


def _item(db, i, runs) -> DashboardItemResponse:
    run = runs.get(i.agent_run_id)
    return DashboardItemResponse(id=str(i.id), position=i.position, analysis=analysis_item(run) if run else None)


@router.post("", response_model=DashboardSummary, status_code=201)
def create(workspace_id: uuid.UUID, body: DashboardCreate, user: CurrentUser, db: DbSession):
    return _summary(dashboard_service.create(db, user, workspace_id, body.name))


@router.get("", response_model=list[DashboardSummary])
def list_all(workspace_id: uuid.UUID, user: CurrentUser, db: DbSession):
    return [_summary(d) for d in dashboard_service.list_all(db, user, workspace_id)]


@router.get("/{dashboard_id}", response_model=DashboardDetail)
def detail(workspace_id: uuid.UUID, dashboard_id: uuid.UUID, user: CurrentUser, db: DbSession):
    d = dashboard_service.get(db, user, workspace_id, dashboard_id)
    runs = dashboard_service.analyses_of(db, d.items)
    return DashboardDetail(id=str(d.id), name=d.name, items=[_item(db, i, runs) for i in d.items])


@router.delete("/{dashboard_id}", status_code=204)
def delete(workspace_id: uuid.UUID, dashboard_id: uuid.UUID, user: CurrentUser, db: DbSession):
    dashboard_service.delete(db, user, workspace_id, dashboard_id)
    return Response(status_code=204)


@router.post("/{dashboard_id}/items", response_model=DashboardItemResponse, status_code=201)
def add_item(workspace_id: uuid.UUID, dashboard_id: uuid.UUID, body: AddItemRequest, user: CurrentUser, db: DbSession):
    item = dashboard_service.add_item(db, user, workspace_id, dashboard_id, body.analysis_id)
    return _item(db, item, dashboard_service.analyses_of(db, [item]))


@router.delete("/{dashboard_id}/items/{item_id}", status_code=204)
def remove_item(workspace_id: uuid.UUID, dashboard_id: uuid.UUID, item_id: uuid.UUID, user: CurrentUser, db: DbSession):
    dashboard_service.remove_item(db, user, workspace_id, dashboard_id, item_id)
    return Response(status_code=204)


@router.get("/{dashboard_id}/items/{item_id}/result", response_model=ResultResponse)
def item_result(workspace_id: uuid.UUID, dashboard_id: uuid.UUID, item_id: uuid.UUID, user: CurrentUser, db: DbSession):
    o = dashboard_service.item_result(db, get_reader_engine(), user, workspace_id, dashboard_id, item_id)
    return ResultResponse(
        columns=o.columns, rows=analysis_service.json_safe_rows(o.rows), truncated=o.truncated,
        duration_ms=o.duration_ms, chart_spec=chart_builder.recommend(o.columns, o.rows, partial=o.hit_limit),
    )  # fmt: skip
