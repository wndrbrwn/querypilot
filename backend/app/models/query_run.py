import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    false,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

STATUS_SUCCESS = "success"
STATUS_REJECTED = "rejected"  # 검증기가 실행 전에 거부
STATUS_ERROR = "error"  # DB 실행 중 오류
STATUS_TIMEOUT = "timeout"


class QueryRun(Base):
    """SQL 실행 기록(감사 로그). 거부된 시도도 남깁니다 (비정상 쿼리 탐지의 근거)."""

    __tablename__ = "query_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('success', 'rejected', 'error', 'timeout')", name="status_valid"
        ),
        Index("ix_query_runs_workspace_id_created_at", "workspace_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    question: Mapped[str | None] = mapped_column(Text)
    submitted_sql: Mapped[str] = mapped_column(Text)  # 제출된 원문
    executed_sql: Mapped[str | None] = mapped_column(Text)  # 검증·재작성 후 실제 실행한 SQL
    status: Mapped[str] = mapped_column(String(20))
    error_code: Mapped[str | None] = mapped_column(String(50))
    error_message: Mapped[str | None] = mapped_column(String(300))
    row_count: Mapped[int | None] = mapped_column(Integer)
    truncated: Mapped[bool] = mapped_column(Boolean, server_default=false())
    duration_ms: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
