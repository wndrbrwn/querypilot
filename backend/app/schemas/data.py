import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class ColumnResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    ordinal: int
    data_type: str
    null_ratio: float
    distinct_count: int
    is_sensitive: bool


class TableResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    row_count: int
    columns: list[ColumnResponse]


class DataSourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    kind: str
    created_at: datetime
    tables: list[TableResponse]


class PreviewResponse(BaseModel):
    columns: list[str]
    rows: list[list[Any]]
