import datetime as dt

import pytest

from app.services import ingest
from app.services.ingest import (
    column_from_strings,
    looks_sensitive_values,
    neutralize_formula,
    sanitize_identifier,
    unique_identifier,
)


def test_sanitize_identifier():
    assert sanitize_identifier("Order Date", "c") == "order_date"
    assert sanitize_identifier("매출 합계", "c") == "매출_합계"
    assert sanitize_identifier("123abc", "c") == "c_123abc"
    assert sanitize_identifier("", "column_1") == "column_1"
    assert sanitize_identifier("!!!", "column_2") == "column_2"
    assert sanitize_identifier("xmin", "c") == "xmin_col"
    assert sanitize_identifier('a"; DROP TABLE x;--', "c") == "a_drop_table_x"
    long = sanitize_identifier("가" * 100, "c")
    assert len(long.encode("utf-8")) <= 63


def test_unique_identifier_adds_suffix():
    taken: set[str] = set()
    assert [unique_identifier("a", taken) for _ in range(3)] == ["a", "a_2", "a_3"]


@pytest.mark.parametrize(
    "vals,expected_type,expected",
    [
        (["1", "2", None], "bigint", [1, 2, None]),
        (["1", "2.5"], "double precision", [1.0, 2.5]),
        (["true", "False"], "boolean", [True, False]),
        (["2024-01-02", None], "date", [dt.date(2024, 1, 2), None]),
        (["2024-01-02 10:30:00"], "timestamp", [dt.datetime(2024, 1, 2, 10, 30)]),
        (["01012345678"], "text", ["01012345678"]),  # 선행 0 보존
        (["007", "8"], "text", ["007", "8"]),
        (["12345678901234567890"], "text", ["12345678901234567890"]),  # int64 초과
        (["a", "1"], "text", ["a", "1"]),
        (["2024-13-45"], "text", ["2024-13-45"]),
        ([None, None], "text", [None, None]),
    ],
)
def test_column_inference(vals, expected_type, expected):
    pg_type, values = column_from_strings(vals)
    assert pg_type == expected_type
    assert values == expected


def test_neutralize_formula():
    assert neutralize_formula("=cmd|' /C calc'!A0") == "'=cmd|' /C calc'!A0"
    assert neutralize_formula("@SUM(1)") == "'@SUM(1)"
    assert neutralize_formula("+cmd|x") == "'+cmd|x"
    assert neutralize_formula("+82-10-1234-5678") == "+82-10-1234-5678"
    assert neutralize_formula("-5") == "-5"
    assert neutralize_formula("-") == "-"
    assert neutralize_formula("hello") == "hello"


def test_value_based_sensitive_detection():
    assert looks_sensitive_values(["a@b.com", "c@d.org", "x@y.io"])
    assert looks_sensitive_values(["010-1234-5678", "010-9999-8888"])
    assert looks_sensitive_values(["900101-1234567"])
    assert not looks_sensitive_values(["apple", "banana", "a@b.com"])
    assert not looks_sensitive_values([])


def test_system_column_names_are_avoided():
    assert ingest.sanitize_identifier("ctid", "c").endswith("_col")
