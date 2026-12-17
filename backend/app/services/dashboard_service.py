"""대시보드: 분석 기록을 카드로 모아 둔다. 카드 데이터는 열 때마다 저장된 SQL 을 재실행한다."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.agent_run import RUN_SUCCESS, AgentRun
from app.models.dashboard import Dashboard, DashboardItem
from app.models.user import User
from app.services import analysis_service, query_service, workspace_service
from app.services.data_service import require_writer

MAX_ITEMS = 12
MAX_DASHBOARDS = 50


def _not_found() -> AppError:
    return AppError(404, "DASHBOARD_NOT_FOUND", "대시보드를 찾을 수 없습니다.")


def _writer_ws(db: Session, user: User, workspace_id: uuid.UUID):
    ws, role = workspace_service.get_workspace(db, user, workspace_id)
    require_writer(role)
    return ws


def create(db: Session, user: User, workspace_id: uuid.UUID, name: str) -> Dashboard:
    ws = _writer_ws(db, user, workspace_id)
    count = db.scalar(select(func.count()).select_from(Dashboard).where(Dashboard.workspace_id == ws.id))
    if (count or 0) >= MAX_DASHBOARDS:
        raise AppError(409, "DASHBOARD_LIMIT_REACHED", "대시보드는 Workspace당 50개까지 만들 수 있습니다.")
    d = Dashboard(workspace_id=ws.id, created_by=user.id, name=name)
    db.add(d)
    db.commit()
    return d


def list_all(db: Session, user: User, workspace_id: uuid.UUID) -> list[Dashboard]:
    ws, _ = workspace_service.get_workspace(db, user, workspace_id)
    return list(
        db.scalars(select(Dashboard).where(Dashboard.workspace_id == ws.id).order_by(Dashboard.created_at.desc()))
    )


def get(db: Session, user: User, workspace_id: uuid.UUID, dashboard_id: uuid.UUID) -> Dashboard:
    ws, _ = workspace_service.get_workspace(db, user, workspace_id)
    d = db.scalar(select(Dashboard).where(Dashboard.id == dashboard_id, Dashboard.workspace_id == ws.id))
    if d is None:
        raise _not_found()
    return d


def delete(db: Session, user: User, workspace_id: uuid.UUID, dashboard_id: uuid.UUID) -> None:
    _writer_ws(db, user, workspace_id)
    db.delete(get(db, user, workspace_id, dashboard_id))
    db.commit()


def analyses_of(db: Session, items: list[DashboardItem]) -> dict[uuid.UUID, AgentRun]:
    ids = [i.agent_run_id for i in items]
    runs = db.scalars(select(AgentRun).where(AgentRun.id.in_(ids))) if ids else []
    return {r.id: r for r in runs}


def add_item(
    db: Session, user: User, workspace_id: uuid.UUID, dashboard_id: uuid.UUID, analysis_id: uuid.UUID
) -> DashboardItem:
    _writer_ws(db, user, workspace_id)
    d = get(db, user, workspace_id, dashboard_id)
    run = analysis_service.get_analysis(db, user, workspace_id, analysis_id)  # 타 Workspace 는 404
    if run.status != RUN_SUCCESS or not run.sql:
        raise AppError(409, "NO_RESULT", "결과가 있는 분석만 추가할 수 있습니다.")
    if len(d.items) >= MAX_ITEMS:
        raise AppError(409, "DASHBOARD_FULL", f"카드는 대시보드당 {MAX_ITEMS}개까지 추가할 수 있습니다.")
    if any(i.agent_run_id == run.id for i in d.items):
        raise AppError(409, "ITEM_EXISTS", "이미 추가된 분석입니다.")
    item = DashboardItem(
        dashboard_id=d.id, agent_run_id=run.id, position=max((i.position for i in d.items), default=0) + 1
    )
    db.add(item)
    db.commit()
    return item


def _item(db: Session, user: User, workspace_id: uuid.UUID, dashboard_id: uuid.UUID, item_id: uuid.UUID):
    d = get(db, user, workspace_id, dashboard_id)
    item = next((i for i in d.items if i.id == item_id), None)
    if item is None:
        raise AppError(404, "DASHBOARD_ITEM_NOT_FOUND", "카드를 찾을 수 없습니다.")
    return d, item


def remove_item(
    db: Session, user: User, workspace_id: uuid.UUID, dashboard_id: uuid.UUID, item_id: uuid.UUID
) -> None:
    _writer_ws(db, user, workspace_id)
    _, item = _item(db, user, workspace_id, dashboard_id, item_id)
    db.delete(item)
    db.commit()


def item_result(
    db: Session, reader: Engine, user: User, workspace_id: uuid.UUID, dashboard_id: uuid.UUID, item_id: uuid.UUID
) -> query_service.QueryOutcome:
    _, item = _item(db, user, workspace_id, dashboard_id, item_id)
    _, outcome = analysis_service.rerun(db, reader, user, workspace_id, item.agent_run_id)
    return outcome
