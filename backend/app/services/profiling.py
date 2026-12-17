"""분석 DB 테이블의 컬럼 메타데이터와 통계(결측 비율, 고유값 수)를 수집합니다."""

import re
from dataclasses import dataclass, field

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.db.identifiers import quote_ident

_SENSITIVE_SUBSTRINGS = ("email", "phone", "passport", "password", "address", "birth", "resident")
_SENSITIVE_TOKENS = {"tel", "mobile", "ssn", "card"}


def is_sensitive_column(name: str) -> bool:
    lowered = name.lower()
    if any(sub in lowered for sub in _SENSITIVE_SUBSTRINGS):
        return True
    return bool(set(re.split(r"[^a-z0-9]+", lowered)) & _SENSITIVE_TOKENS)


def logical_type(pg_type: str) -> str:
    t = pg_type.lower()
    if t in ("smallint", "integer", "bigint"):
        return "integer"
    if t in ("numeric", "real", "double precision", "decimal"):
        return "numeric"
    if t == "boolean":
        return "boolean"
    if t == "date":
        return "date"
    if t.startswith("timestamp"):
        return "timestamp"
    return "text"


@dataclass
class ColumnProfile:
    name: str
    ordinal: int
    data_type: str
    null_ratio: float = 0.0
    distinct_count: int = 0
    is_sensitive: bool = False


@dataclass
class TableProfile:
    name: str
    row_count: int = 0
    columns: list[ColumnProfile] = field(default_factory=list)


def profile_tables(conn: Connection, schema: str, table_names: list[str]) -> list[TableProfile]:
    rows = conn.execute(
        text(
            "SELECT table_name, column_name, ordinal_position, data_type "
            "FROM information_schema.columns WHERE table_schema = :s "
            "ORDER BY table_name, ordinal_position"
        ),
        {"s": schema},
    ).all()

    wanted = set(table_names)
    by_table: dict[str, list[ColumnProfile]] = {}
    for table_name, column_name, ordinal, pg_type in rows:
        if table_name in wanted:
            by_table.setdefault(table_name, []).append(
                ColumnProfile(
                    name=column_name,
                    ordinal=ordinal,
                    data_type=logical_type(pg_type),
                    is_sensitive=is_sensitive_column(column_name),
                )
            )

    profiles: list[TableProfile] = []
    s = quote_ident(schema)
    for table_name in sorted(by_table):
        cols = by_table[table_name]
        select_parts = ["count(*) AS n"]
        for i, c in enumerate(cols):
            q = quote_ident(c.name)
            select_parts.append(f"count({q}) AS nn_{i}")
            select_parts.append(f"count(DISTINCT {q}) AS d_{i}")
        stats = conn.execute(
            text(f"SELECT {', '.join(select_parts)} FROM {s}.{quote_ident(table_name)}")
        ).one()
        n = stats[0]
        for i, c in enumerate(cols):
            non_null, distinct = stats[1 + 2 * i], stats[2 + 2 * i]
            c.null_ratio = round(1 - non_null / n, 4) if n else 0.0
            c.distinct_count = distinct
        profiles.append(TableProfile(name=table_name, row_count=n, columns=cols))
    return profiles
