import uuid

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.user import User
from app.models.workspace import ROLE_OWNER, Workspace
from app.repositories import workspace_repository


def create_workspace(db: Session, user: User, name: str) -> tuple[Workspace, str]:
    ws = workspace_repository.create_with_owner(db, name, user.id)
    db.commit()
    return ws, ROLE_OWNER


def list_workspaces(db: Session, user: User) -> list[tuple[Workspace, str]]:
    return workspace_repository.list_for_user(db, user.id)


def get_workspace(db: Session, user: User, workspace_id: uuid.UUID) -> tuple[Workspace, str]:
    found = workspace_repository.get_for_member(db, workspace_id, user.id)
    if found is None:  # 존재 여부를 숨기기 위해 비멤버는 404
        raise AppError(404, "WORKSPACE_NOT_FOUND", "Workspace를 찾을 수 없습니다.")
    return found


def rename_workspace(
    db: Session, user: User, workspace_id: uuid.UUID, name: str
) -> tuple[Workspace, str]:
    ws, role = get_workspace(db, user, workspace_id)
    if role != ROLE_OWNER:
        raise AppError(403, "FORBIDDEN", "이 작업을 수행할 권한이 없습니다.")
    ws.name = name
    db.commit()
    return ws, role
