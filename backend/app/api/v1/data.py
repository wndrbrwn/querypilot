import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.concurrency import run_in_threadpool

from app.api.deps import AnalyticsEngine, AppSettings, CurrentUser, DbSession
from app.core.errors import AppError
from app.core.rate_limit import limit_by_user
from app.schemas.data import DataSourceResponse, PreviewResponse
from app.services import data_service, upload_service

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["data"])


def _too_large(limit: int) -> AppError:
    return AppError(413, "FILE_TOO_LARGE", f"파일은 최대 {limit // (1024 * 1024)}MB까지 업로드할 수 있습니다.")


@router.post("/data-sources/sample", response_model=DataSourceResponse, status_code=201)
def load_sample(
    workspace_id: uuid.UUID, user: CurrentUser, db: DbSession, analytics: AnalyticsEngine
):
    return data_service.load_sample(db, analytics, user, workspace_id)


@router.post(
    "/data-sources/upload",
    response_model=DataSourceResponse,
    status_code=201,
    dependencies=[Depends(limit_by_user("upload"))],
)
async def upload_file(
    workspace_id: uuid.UUID,
    request: Request,
    user: CurrentUser,
    db: DbSession,
    analytics: AnalyticsEngine,
    settings: AppSettings,
    filename: Annotated[str, Query(min_length=1, max_length=255)],
):
    """요청 본문 = 파일 바이트(multipart 아님). 파일명은 표시용일 뿐 저장 경로에 쓰지 않습니다."""
    ws = await run_in_threadpool(upload_service.authorize, db, user, workspace_id)

    limit = settings.max_upload_bytes
    declared = request.headers.get("content-length")
    if declared is not None and declared.isdigit() and int(declared) > limit:
        raise _too_large(limit)
    chunks: list[bytes] = []
    total = 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > limit:
            raise _too_large(limit)
        chunks.append(chunk)

    return await run_in_threadpool(
        upload_service.import_file, db, analytics, ws, user, filename, b"".join(chunks)
    )


@router.get("/data-sources", response_model=list[DataSourceResponse])
def list_data_sources(workspace_id: uuid.UUID, user: CurrentUser, db: DbSession):
    return data_service.list_data_sources(db, user, workspace_id)


@router.delete("/data-sources/{source_id}", status_code=204)
def delete_data_source(
    workspace_id: uuid.UUID,
    source_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    analytics: AnalyticsEngine,
) -> Response:
    data_service.delete_data_source(db, analytics, user, workspace_id, source_id)
    return Response(status_code=204)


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
