from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.schemas.chart import ChartSpec
from app.services.chart_builder import recommend


def test_single_row_or_column_is_table():
    assert recommend(["n"], [[1], [2]]).type == "table"
    assert recommend(["a", "n"], [["x", 1]]).type == "table"


def test_text_category_few_rows_is_pie():
    s = recommend(["region", "n"], [["서울", 3], ["부산", Decimal("2.5")]])
    assert (s.type, s.x, s.y) == ("pie", "region", ["n"])


def test_partial_result_uses_bar_not_pie():
    """상위 3개만 뽑은 결과를 전체 비중처럼 보이게 하지 않는다."""
    rows = [["경기", 3], ["제주", 2], ["서울", 1]]
    assert recommend(["region", "n"], rows, partial=True).type == "bar"


def test_negative_values_use_bar_not_pie():
    assert recommend(["k", "n"], [["a", -1], ["b", 2]]).type == "bar"


def test_many_categories_bar_then_table():
    rows = [[f"c{i}", i] for i in range(20)]
    assert recommend(["k", "n"], rows).type == "bar"
    assert recommend(["k", "n"], [[f"c{i}", i] for i in range(60)]).type == "table"


def test_temporal_is_line_with_up_to_three_series():
    rows = [[date(2026, 1, i + 1), i, i * 2, i * 3, i * 4] for i in range(5)]
    s = recommend(["d", "a", "b", "c", "e"], rows)
    assert s.type == "line" and s.y == ["a", "b", "c"]


def test_numeric_x_or_no_numeric_y_is_table():
    assert recommend(["id", "n"], [[1, 2], [2, 3]]).type == "table"
    assert recommend(["a", "b"], [["x", "y"], ["z", "w"]]).type == "table"


def test_chart_spec_schema_validation():
    with pytest.raises(ValidationError):
        ChartSpec(type="bar", x="a")  # y 없음
    with pytest.raises(ValidationError):
        ChartSpec(type="pie", x="a", y=["b", "c"])
    with pytest.raises(ValidationError):
        ChartSpec(type="table", x="a")
    with pytest.raises(ValidationError):
        ChartSpec(type="bar", x="a", y=["1", "2", "3", "4"])
    with pytest.raises(ValueError):
        ChartSpec(type="bar", x="a", y=["b"]).check_columns(["a"])
