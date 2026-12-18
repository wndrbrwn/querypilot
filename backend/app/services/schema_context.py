"""LLM 프롬프트용 스키마 컨텍스트.

앱 DB 메타데이터(허용 목록의 근거)에서만 만듭니다. 분석 DB 의 값은 직접 읽지 않으며, 예외는
`value_samples`(저카디널리티·비민감 텍스트 컬럼의 고유값을 메타데이터에 캐시한 것, ADR 0013)뿐입니다.
"""

import json
import uuid

from sqlalchemy.orm import Session

from app.models.data_source import DataSource
from app.repositories import data_repository


def build_schema_context(
    db: Session, workspace_id: uuid.UUID, with_values: bool = True, sources: list[DataSource] | None = None
) -> str | None:
    """데이터가 없으면 None. 테이블명은 schema 없이 씁니다 (검증기가 Workspace schema 로 고정)."""
    lines: list[str] = []
    for source in sources if sources is not None else data_repository.list_sources(db, workspace_id):
        for table in source.tables:
            lines.append(f"TABLE {table.physical_name}  -- {table.row_count} rows")
            for c in table.columns:
                note = "  -- 민감 정보(결과에 그대로 노출하지 말 것)" if c.is_sensitive else ""
                if (
                    with_values and c.value_samples and not c.is_sensitive
                ):  # JSON 인코딩: 값 속 따옴표·지시문이 프롬프트 구조를 깨지 못하게 한다
                    note = "  -- values: " + json.dumps(c.value_samples, ensure_ascii=False)
                lines.append(f"  {c.name} {c.data_type}{note}")
    return "\n".join(lines) if lines else None


def sensitive_columns(db: Session, workspace_id: uuid.UUID, sources: list[DataSource] | None = None) -> frozenset[str]:
    return frozenset(
        c.name.lower()
        for s in (sources if sources is not None else data_repository.list_sources(db, workspace_id))
        for t in s.tables
        for c in t.columns
        if c.is_sensitive
    )


def mask_rows(
    columns: list[str], rows: list[list], sensitive: frozenset[str], limit: int, cell_chars: int = 100
) -> list[list]:
    """민감 컬럼 값은 ***, 나머지는 문자열로 절단해 최대 limit 행만 돌려준다 (LLM·보고서 공용)."""
    hidden = {i for i, c in enumerate(columns) if c.lower() in sensitive}
    return [
        ["***" if i in hidden else (str(v)[:cell_chars] if v is not None else None) for i, v in enumerate(r)]
        for r in rows[:limit]
    ]
