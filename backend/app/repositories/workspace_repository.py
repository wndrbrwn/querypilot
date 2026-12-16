import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.workspace import ROLE_OWNER, Workspace, WorkspaceMember


def create_with_owner(db: Session, name: str, owner_id: uuid.UUID) -> Workspace:
    ws = Workspace(name=name)
    db.add(ws)
    db.flush()
    db.add(WorkspaceMember(workspace_id=ws.id, user_id=owner_id, role=ROLE_OWNER))
    db.flush()
    db.refresh(ws)
    return ws


def list_for_user(db: Session, user_id: uuid.UUID) -> list[tuple[Workspace, str]]:
    rows = db.execute(
        select(Workspace, WorkspaceMember.role)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(WorkspaceMember.user_id == user_id)
        .order_by(Workspace.created_at, Workspace.id)
    ).all()
    return [(ws, role) for ws, role in rows]


def get_for_member(
    db: Session, workspace_id: uuid.UUID, user_id: uuid.UUID
) -> tuple[Workspace, str] | None:
    row = db.execute(
        select(Workspace, WorkspaceMember.role)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(Workspace.id == workspace_id, WorkspaceMember.user_id == user_id)
    ).first()
    return (row[0], row[1]) if row else None
