"""결과 모양(컬럼 값 종류·행 수)으로 차트 유형을 결정적으로 추천합니다 (LLM 호출 없음)."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from app.schemas.chart import ChartSpec

MAX_CATEGORIES = 50  # 막대 차트 상한
MAX_PIE_SLICES = 8
MAX_POINTS = 200  # 선 그래프 상한
TABLE = ChartSpec(type="table")


def _kind(values: list[Any]) -> str:
    non_null = [v for v in values if v is not None]
    if not non_null:
        return "empty"
    if all(isinstance(v, (int, float, Decimal)) and not isinstance(v, bool) for v in non_null):
        return "numeric"
    if all(isinstance(v, (date, datetime)) for v in non_null):
        return "temporal"
    return "text"


def recommend(columns: list[str], rows: list[list[Any]], *, partial: bool = False) -> ChartSpec:
    """partial: 상위 N 처럼 전체의 일부일 수 있는 결과. 원형 차트는 전체 비중으로 읽히므로 쓰지 않는다."""
    if len(columns) < 2 or len(rows) < 2:
        return TABLE
    kinds = [_kind([r[i] for r in rows]) for i in range(len(columns))]
    ys = [c for c, k in zip(columns[1:], kinds[1:], strict=True) if k == "numeric"][:3]
    if not ys or kinds[0] not in ("text", "temporal", "numeric"):
        return TABLE
    x = columns[0]
    n = len(rows)
    if kinds[0] == "temporal":
        return ChartSpec(type="line", x=x, y=ys) if n <= MAX_POINTS else TABLE
    if kinds[0] == "numeric":  # 숫자 x 는 범주가 아니므로 표
        return TABLE
    if n > MAX_CATEGORIES:
        return TABLE
    if not partial and len(ys) == 1 and n <= MAX_PIE_SLICES:
        y_idx = columns.index(ys[0])
        if all((r[y_idx] or 0) >= 0 for r in rows):
            return ChartSpec(type="pie", x=x, y=ys)
    return ChartSpec(type="bar", x=x, y=ys)
