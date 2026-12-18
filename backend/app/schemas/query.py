from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.chart import ChartSpec


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)

    @field_validator("question")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("question must not be blank")
        return v


class AskResponse(BaseModel):
    question: str
    explanation: str
    clarification: str | None
    sql: str | None
    columns: list[str]
    rows: list[list[Any]]
    truncated: bool
    run_id: str | None
    duration_ms: int | None
    attempts: int
    intent: str | None
    insight: str | None
    chart_spec: ChartSpec | None
    agent_run_id: str
    plan: list[str] | None = None  # 복합 질문의 분석 계획(없으면 null)


class AnalysisItem(BaseModel):
    id: str
    question: str
    status: Literal["success", "clarification", "failed"]
    intent: str | None
    sql: str | None
    row_count: int | None
    insight: str | None
    chart_spec: ChartSpec | None
    is_favorite: bool
    error_code: str | None
    created_at: str


class AnalysisList(BaseModel):
    items: list[AnalysisItem]
    total: int


class FavoriteRequest(BaseModel):
    is_favorite: bool


class ResultResponse(BaseModel):
    columns: list[str]
    rows: list[list[Any]]
    truncated: bool
    duration_ms: int
    chart_spec: ChartSpec | None
