from typing import Any

from pydantic import BaseModel, Field, field_validator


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
    agent_run_id: str
