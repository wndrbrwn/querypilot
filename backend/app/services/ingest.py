"""파싱된 표를 PostgreSQL 컬럼 타입으로 추론·변환하고 분석 DB에 적재합니다."""

import math
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.db.identifiers import MAX_IDENT_BYTES, quote_ident
from app.services.tabular import ParsedTable

INSERT_CHUNK = 2000
_SYSTEM_COLUMNS = {"tableoid", "xmin", "cmin", "xmax", "cmax", "ctid"}

_INT_RE = re.compile(r"[+-]?(0|[1-9]\d{0,17})")
_DIGITS_RE = re.compile(r"[+-]?\d+")
_FLOAT_RE = re.compile(r"[+-]?(\d+\.\d*|\.\d+|\d+)([eE][+-]?\d+)?")
_LEADING_ZERO_RE = re.compile(r"[+-]?0\d")
_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
_TS_RE = re.compile(r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(:\d{2}(\.\d{1,6})?)?")
_NUMERIC_LIKE = re.compile(r"[+\-]?[\d\s().,+\-]*\d[\d\s().,+\-]*")

_EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
_PHONE_RE = re.compile(r"\+?\d{1,3}[-\s]?(\d{2,4}[-\s]?)?\d{3,4}[-\s]?\d{4}")
_RRN_RE = re.compile(r"\d{6}-?[1-4]\d{6}")


@dataclass
class PreparedColumn:
    name: str
    pg_type: str  # 고정 집합: bigint, double precision, boolean, date, timestamp, text
    values: list[Any]
    sensitive_by_value: bool = False


@dataclass
class PreparedTable:
    display_name: str
    physical_name: str
    columns: list[PreparedColumn]
    n_rows: int


# ---------- 식별자 ----------


def _truncate_bytes(s: str, limit: int = MAX_IDENT_BYTES) -> str:
    while len(s.encode("utf-8")) > limit:
        s = s[:-1]
    return s.rstrip("_")


def sanitize_identifier(raw: str, fallback: str) -> str:
    s = unicodedata.normalize("NFKC", str(raw)).strip().lower()
    s = re.sub(r"\W+", "_", s).strip("_")
    if not s:
        s = fallback
    if re.match(r"\d", s):
        s = "c_" + s
    s = _truncate_bytes(s) or fallback
    if s in _SYSTEM_COLUMNS:
        s += "_col"
    try:
        quote_ident(s)
    except ValueError:
        s = fallback
    return s


def unique_identifier(base: str, taken: set[str]) -> str:
    """base 가 taken 에 있으면 _2, _3 ... 을 붙이고 taken 에 추가한 뒤 돌려줍니다."""
    candidate, n = base, 1
    while candidate in taken:
        n += 1
        suffix = f"_{n}"
        candidate = _truncate_bytes(base, MAX_IDENT_BYTES - len(suffix)) + suffix
    taken.add(candidate)
    return candidate


# ---------- CSV 수식 주입 완화 ----------


def neutralize_formula(v: str) -> str:
    """스프레드시트에서 수식으로 실행될 수 있는 문자열 앞에 ' 를 붙입니다.

    전화번호(+82-10-...)나 음수처럼 숫자로 보이는 값은 그대로 둡니다.
    """
    if not v or v in ("-", "+"):
        return v
    first = v[0]
    if first in "=@\t\r":
        return "'" + v
    if first in "+-" and not _NUMERIC_LIKE.fullmatch(v):
        return "'" + v
    return v


# ---------- 값 기반 민감정보 탐지 ----------


def looks_sensitive_values(values: list[Any]) -> bool:
    sample = [v for v in values if isinstance(v, str)][:200]
    if not sample:
        return False
    hits = sum(
        1 for v in sample if _EMAIL_RE.fullmatch(v) or _PHONE_RE.fullmatch(v) or _RRN_RE.fullmatch(v)
    )
    return hits / len(sample) >= 0.5


# ---------- 타입 추론 ----------


def _clean_text(v: str) -> str:
    return neutralize_formula(v.replace("\x00", ""))


def column_from_strings(vals: list[str | None]) -> tuple[str, list[Any]]:
    """CSV 열(문자열)에서 타입을 추론합니다. 선행 0이 있거나 18자리를 넘는 숫자는 텍스트로 둡니다."""
    nonnull = [v.strip() for v in vals if v is not None]
    if not nonnull:
        return "text", [None] * len(vals)

    def convert(fn) -> list[Any]:
        return [None if v is None else fn(v.strip()) for v in vals]

    lowered = {v.lower() for v in nonnull}
    if lowered <= {"true", "false"}:
        return "boolean", convert(lambda s: s.lower() == "true")
    if all(_INT_RE.fullmatch(v) for v in nonnull):
        return "bigint", convert(int)
    is_float = all(
        _FLOAT_RE.fullmatch(v) and not _LEADING_ZERO_RE.match(v) and not _DIGITS_RE.fullmatch(v)
        or _INT_RE.fullmatch(v)
        for v in nonnull
    )
    if is_float:
        try:
            return "double precision", convert(_to_finite_float)
        except ValueError:
            pass
    if all(_DATE_RE.fullmatch(v) for v in nonnull):
        try:
            return "date", convert(date.fromisoformat)
        except ValueError:
            pass
    if all(_TS_RE.fullmatch(v) for v in nonnull):
        try:
            return "timestamp", convert(datetime.fromisoformat)
        except ValueError:
            pass
    return "text", [None if v is None else _clean_text(v) for v in vals]


def _to_finite_float(s: str) -> float:
    f = float(s)
    if math.isinf(f) or math.isnan(f):
        raise ValueError("non-finite")
    return f


def column_from_series(s: pd.Series) -> tuple[str, list[Any]]:
    """Excel 열(pandas dtype 보존)에서 타입을 추론합니다."""
    api = pd.api.types
    if api.is_bool_dtype(s):
        return "boolean", [None if pd.isna(v) else bool(v) for v in s]
    if api.is_integer_dtype(s):
        return "bigint", [None if pd.isna(v) else int(v) for v in s]
    if api.is_float_dtype(s):
        out = [None if pd.isna(v) or math.isinf(v) else float(v) for v in s]
        return "double precision", out
    if api.is_datetime64_any_dtype(s):
        if getattr(s.dt, "tz", None) is not None:
            s = s.dt.tz_localize(None)
        nonnull = s.dropna()
        if len(nonnull) and (nonnull == nonnull.dt.normalize()).all():
            return "date", [None if pd.isna(v) else v.date() for v in s]
        return "timestamp", [None if pd.isna(v) else v.to_pydatetime() for v in s]
    return "text", [None if pd.isna(v) else _clean_text(str(v)) for v in s]


# ---------- 표 준비 / 적재 ----------


def prepare_table(parsed: ParsedTable, display_name: str, physical_name: str) -> PreparedTable:
    df = parsed.df
    taken: set[str] = set()
    names = [
        unique_identifier(sanitize_identifier(str(c), f"column_{i + 1}"), taken)
        for i, c in enumerate(df.columns)
    ]
    columns: list[PreparedColumn] = []
    for i, name in enumerate(names):
        series = df.iloc[:, i]
        if parsed.from_csv:
            raw = [None if pd.isna(v) else str(v) for v in series]
            pg_type, values = column_from_strings(raw)
        else:
            pg_type, values = column_from_series(series)
        col = PreparedColumn(name=name, pg_type=pg_type, values=values)
        if pg_type == "text":
            col.sensitive_by_value = looks_sensitive_values(values)
        columns.append(col)
    return PreparedTable(
        display_name=display_name,
        physical_name=physical_name,
        columns=columns,
        n_rows=len(df),
    )


def create_and_insert(conn: Connection, schema: str, table: PreparedTable) -> None:
    target = f"{quote_ident(schema)}.{quote_ident(table.physical_name)}"
    col_defs = ", ".join(f"{quote_ident(c.name)} {c.pg_type}" for c in table.columns)
    conn.execute(text(f"CREATE TABLE {target} ({col_defs})"))

    col_names = ", ".join(quote_ident(c.name) for c in table.columns)
    binds = ", ".join(f":p{i}" for i in range(len(table.columns)))
    stmt = text(f"INSERT INTO {target} ({col_names}) VALUES ({binds})")
    rows = [
        {f"p{i}": v for i, v in enumerate(row)} for row in zip(*(c.values for c in table.columns), strict=True)
    ]
    for start in range(0, len(rows), INSERT_CHUNK):
        conn.execute(stmt, rows[start : start + INSERT_CHUNK])
