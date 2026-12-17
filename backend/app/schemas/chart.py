from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ChartSpec(BaseModel):
    """차트 설정. 화면에 그리기 전에 항상 이 스키마로 검증합니다 (지침 4-F)."""

    # 응답 스키마에서 기본값 있는 필드도 required 로 표시 → 생성되는 프론트 타입이 optional 이 되지 않게
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    type: Literal["bar", "line", "pie", "table"]
    x: str | None = None
    y: list[str] = Field(default_factory=list, max_length=3)

    @model_validator(mode="after")
    def _shape(self):
        if self.type == "table":
            if self.x is not None or self.y:
                raise ValueError("table chart has no axes")
        else:
            if not self.x or not self.y:
                raise ValueError("x and y are required")
            if self.type == "pie" and len(self.y) != 1:
                raise ValueError("pie needs exactly one y")
        return self

    def check_columns(self, columns: list[str]) -> "ChartSpec":
        used = ([self.x] if self.x else []) + self.y
        if any(c not in columns for c in used):
            raise ValueError("chart references unknown column")
        return self
