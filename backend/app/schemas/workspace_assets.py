import uuid

from pydantic import BaseModel, Field, field_validator

from app.schemas.query import AnalysisItem


def _strip_nonblank(v: str) -> str:
    v = v.strip()
    if not v:
        raise ValueError("must not be blank")
    return v


class DashboardCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    _strip = field_validator("name")(_strip_nonblank)


class DashboardSummary(BaseModel):
    id: str
    name: str
    item_count: int
    created_at: str


class DashboardItemResponse(BaseModel):
    id: str
    position: int
    analysis: AnalysisItem | None  # 원본 분석 기록이 사라진 경우 None


class DashboardDetail(BaseModel):
    id: str
    name: str
    items: list[DashboardItemResponse]


class AddItemRequest(BaseModel):
    analysis_id: uuid.UUID


class ReportCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    analysis_ids: list[uuid.UUID] = Field(min_length=1, max_length=20)
    _strip = field_validator("title")(_strip_nonblank)


class ReportSummary(BaseModel):
    id: str
    title: str
    item_count: int
    created_at: str


class ReportDetail(ReportSummary):
    items: list[AnalysisItem]
