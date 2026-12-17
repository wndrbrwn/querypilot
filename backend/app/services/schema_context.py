"""LLM 프롬프트용 스키마 컨텍스트.

앱 DB 메타데이터(허용 목록의 근거)에서만 만들며 분석 DB 의 실제 값은 읽지 않습니다.
(샘플 값 노출은 하지 않는다 = 민감 데이터가 프롬프트로 나갈 경로 자체가 없음. ADR 0006)
"""

import uuid

from sqlalchemy.orm import Session

from app.repositories import data_repository


def build_schema_context(db: Session, workspace_id: uuid.UUID) -> str | None:
    """데이터가 없으면 None. 테이블명은 schema 없이 씁니다 (검증기가 Workspace schema 로 고정)."""
    lines: list[str] = []
    for source in data_repository.list_sources(db, workspace_id):
        for table in source.tables:
            lines.append(f"TABLE {table.physical_name}  -- {table.row_count} rows")
            for c in table.columns:
                note = "  -- 민감 정보(결과에 그대로 노출하지 말 것)" if c.is_sensitive else ""
                lines.append(f"  {c.name} {c.data_type}{note}")
    return "\n".join(lines) if lines else None
