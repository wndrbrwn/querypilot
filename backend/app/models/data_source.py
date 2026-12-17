import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    false,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

KIND_SAMPLE = "sample"
KIND_UPLOAD = "upload"


class DataSource(Base):
    __tablename__ = "data_sources"
    __table_args__ = (
        UniqueConstraint("workspace_id", "name"),
        CheckConstraint("kind IN ('sample', 'upload')", name="kind_valid"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(100))
    kind: Mapped[str] = mapped_column(String(20))
    schema_name: Mapped[str] = mapped_column(String(63))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    tables: Mapped[list["SourceTable"]] = relationship(
        back_populates="data_source", cascade="all, delete-orphan", order_by="SourceTable.name"
    )


class SourceTable(Base):
    __tablename__ = "source_tables"
    __table_args__ = (UniqueConstraint("data_source_id", "name"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    data_source_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("data_sources.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(100))
    physical_name: Mapped[str] = mapped_column(String(63))
    row_count: Mapped[int] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    data_source: Mapped[DataSource] = relationship(back_populates="tables")
    columns: Mapped[list["SourceColumn"]] = relationship(
        back_populates="table", cascade="all, delete-orphan", order_by="SourceColumn.ordinal"
    )


class SourceColumn(Base):
    __tablename__ = "source_columns"
    __table_args__ = (UniqueConstraint("source_table_id", "name"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    source_table_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("source_tables.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(63))
    ordinal: Mapped[int] = mapped_column(Integer)
    data_type: Mapped[str] = mapped_column(String(20))
    null_ratio: Mapped[float] = mapped_column(Float)
    distinct_count: Mapped[int] = mapped_column(BigInteger)
    is_sensitive: Mapped[bool] = mapped_column(Boolean, server_default=false())
    # 저카디널리티·비민감 텍스트 컬럼의 고유값(프롬프트용, ADR 0013). None = 아직 계산 안 함, [] = 대상 아님/부적합
    value_samples: Mapped[list[str] | None] = mapped_column(JSON)

    table: Mapped[SourceTable] = relationship(back_populates="columns")
