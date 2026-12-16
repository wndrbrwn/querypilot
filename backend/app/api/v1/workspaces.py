import uuid

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.models.workspace import Workspace
from app.schemas.workspace import WorkspaceCreate, WorkspaceResponse, WorkspaceUpdate
from app.services import workspace_service

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


def _to_response(ws: Workspace, role: str) -> WorkspaceResponse:
    return WorkspaceResponse(id=ws.id, name=ws.name, role=role, created_at=ws.created_at)


@router.post("", response_model=WorkspaceResponse, status_code=201)
def create_workspace(body: WorkspaceCreate, user: CurrentUser, db: DbSession):
    return _to_response(*workspace_service.create_workspace(db, user, body.name))


@router.get("", response_model=list[WorkspaceResponse])
def list_workspaces(user: CurrentUser, db: DbSession):
    return [_to_response(ws, role) for ws, role in workspace_service.list_workspaces(db, user)]


@router.get("/{workspace_id}", response_model=WorkspaceResponse)
def get_workspace(workspace_id: uuid.UUID, user: CurrentUser, db: DbSession):
    return _to_response(*workspace_service.get_workspace(db, user, workspace_id))


@router.patch("/{workspace_id}", response_model=WorkspaceResponse)
def rename_workspace(
    workspace_id: uuid.UUID, body: WorkspaceUpdate, user: CurrentUser, db: DbSession
):
    return _to_response(*workspace_service.rename_workspace(db, user, workspace_id, body.name))
