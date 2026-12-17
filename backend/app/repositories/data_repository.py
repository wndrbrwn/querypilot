import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.data_source import DataSource, SourceColumn, SourceTable
from app.models.upload import Upload
from app.services.profiling import TableProfile


def get_source_by_name(db: Session, workspace_id: uuid.UUID, name: str) -> DataSource | None:
    return db.scalar(
        select(DataSource).where(DataSource.workspace_id == workspace_id, DataSource.name == name)
    )


def get_source(db: Session, workspace_id: uuid.UUID, source_id: uuid.UUID) -> DataSource | None:
    return db.scalar(
        select(DataSource)
        .where(DataSource.id == source_id, DataSource.workspace_id == workspace_id)
        .options(selectinload(DataSource.tables))
    )


def source_names(db: Session, workspace_id: uuid.UUID) -> set[str]:
    return set(db.scalars(select(DataSource.name).where(DataSource.workspace_id == workspace_id)))


def physical_names(db: Session, workspace_id: uuid.UUID) -> set[str]:
    return set(
        db.scalars(
            select(SourceTable.physical_name)
            .join(DataSource, SourceTable.data_source_id == DataSource.id)
            .where(DataSource.workspace_id == workspace_id)
        )
    )


def create_source(
    db: Session,
    workspace_id: uuid.UUID,
    name: str,
    kind: str,
    schema_name: str,
    profiles: list[TableProfile],
    display_names: dict[str, str] | None = None,
) -> DataSource:
    """display_names: {물리 테이블명: 화면 표시 이름}. 없으면 물리 이름을 그대로 씁니다."""
    display_names = display_names or {}
    source = DataSource(workspace_id=workspace_id, name=name, kind=kind, schema_name=schema_name)
    for tp in profiles:
        table = SourceTable(
            name=display_names.get(tp.name, tp.name), physical_name=tp.name, row_count=tp.row_count
        )
        table.columns = [
            SourceColumn(
                name=c.name,
                ordinal=c.ordinal,
                data_type=c.data_type,
                null_ratio=c.null_ratio,
                distinct_count=c.distinct_count,
                is_sensitive=c.is_sensitive,
            )
            for c in tp.columns
        ]
        source.tables.append(table)
    db.add(source)
    db.flush()
    db.refresh(source)
    return source


def create_upload(
    db: Session,
    workspace_id: uuid.UUID,
    data_source_id: uuid.UUID,
    user_id: uuid.UUID,
    original_filename: str,
    size_bytes: int,
    sha256: str,
) -> Upload:
    upload = Upload(
        workspace_id=workspace_id,
        data_source_id=data_source_id,
        user_id=user_id,
        original_filename=original_filename,
        size_bytes=size_bytes,
        sha256=sha256,
    )
    db.add(upload)
    db.flush()
    return upload


def list_sources(db: Session, workspace_id: uuid.UUID) -> list[DataSource]:
    return list(
        db.scalars(
            select(DataSource)
            .where(DataSource.workspace_id == workspace_id)
            .order_by(DataSource.created_at, DataSource.id)
            .options(selectinload(DataSource.tables).selectinload(SourceTable.columns))
        )
    )


def get_table(
    db: Session, workspace_id: uuid.UUID, table_id: uuid.UUID
) -> tuple[SourceTable, DataSource] | None:
    """workspace_id 로 반드시 필터링합니다 (다른 Workspace의 table_id 접근 차단)."""
    row = db.execute(
        select(SourceTable, DataSource)
        .join(DataSource, SourceTable.data_source_id == DataSource.id)
        .where(SourceTable.id == table_id, DataSource.workspace_id == workspace_id)
    ).first()
    return (row[0], row[1]) if row else None
