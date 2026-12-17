import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import AnalyticsEngine, CurrentUser, DbSession
from app.schemas.data import DataSourceResponse, PreviewResponse
from app.services import data_service

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["data"])


@router.post("/data-sources/sample", response_model=DataSourceResponse, status_code=201)
def load_sample(
    workspace_id: uuid.UUID, user: CurrentUser, db: DbSession, analytics: AnalyticsEngine
):
    return data_service.load_sample(db, analytics, user, workspace_id)


@router.get("/data-sources", response_model=list[DataSourceResponse])
def list_data_sources(workspace_id: uuid.UUID, user: CurrentUser, db: DbSession):
    return data_service.list_data_sources(db, user, workspace_id)


@router.get("/tables/{table_id}/preview", response_model=PreviewResponse)
def preview_table(
    workspace_id: uuid.UUID,
    table_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    analytics: AnalyticsEngine,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
):
    columns, rows = data_service.preview_table(db, analytics, user, workspace_id, table_id, limit)
    return PreviewResponse(columns=columns, rows=rows)
