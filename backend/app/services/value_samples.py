"""저카디널리티·비민감 텍스트 컬럼의 고유값을 메타데이터에 캐시해 프롬프트에 쓴다 (ADR 0013).

모델이 컬럼 값을 모르면 `status = '완료'` 처럼 존재하지 않는 값으로 필터해 0행(조용한 오답)을 낸다.
데이터 값이 LLM 공급자로 나가는 경로이므로 대상을 좁게 제한한다:
  - 텍스트 컬럼, 민감 컬럼 아님, 고유값 1~MAX_DISTINCT 개
  - 모든 값이 MAX_VALUE_CHARS 이하, 개행·제어문자 없음, 이메일/전화번호 형태 아님
  하나라도 어기면 그 컬럼은 값을 보내지 않는다([] 로 표시해 다시 조회하지 않음).
계산은 최초 질문 때 읽기 전용 엔진으로 한 번만 하고, 이후에는 앱 DB 메타데이터에서 읽는다.
"""

import re
import uuid

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.db.identifiers import quote_ident
from app.db.workspace_roles import role_for_schema
from app.repositories import data_repository

MAX_DISTINCT = 20
MAX_VALUE_CHARS = 40
_CONTROL = re.compile(r"[\x00-\x1f\x7f  ]")
_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
_PHONE = re.compile(r"^\+?[\d\-\s()]{9,}$")
_LONG_DIGITS = re.compile(r"\d{6,}")  # 주민번호·카드번호 등 긴 숫자열


def _eligible(col) -> bool:
    return (
        col.data_type == "text"
        and not col.is_sensitive
        and 1 <= col.distinct_count <= MAX_DISTINCT
        and col.value_samples is None
    )


def _acceptable(values: list) -> bool:
    if not values or len(values) > MAX_DISTINCT:
        return False
    for v in values:
        if not isinstance(v, str) or not v.strip() or len(v) > MAX_VALUE_CHARS:
            return False
        if _CONTROL.search(v) or _EMAIL.search(v) or _PHONE.match(v) or _LONG_DIGITS.search(v):
            return False
    return True


def ensure_value_samples(db: Session, reader: Engine, workspace_id: uuid.UUID) -> None:
    changed = False
    for source in data_repository.list_sources(db, workspace_id):
        for table in source.tables:
            for col in table.columns:
                if not _eligible(col):
                    continue
                sql = (
                    f"SELECT DISTINCT {quote_ident(col.name)} FROM "
                    f"{quote_ident(source.schema_name)}.{quote_ident(table.physical_name)} "
                    f"WHERE {quote_ident(col.name)} IS NOT NULL "
                    f"ORDER BY 1 LIMIT {MAX_DISTINCT + 1}"
                )
                with reader.connect() as conn:
                    # AI SQL 과 같은 Workspace 롤로만 읽는다(ADR 0017)
                    role = quote_ident(role_for_schema(source.schema_name))
                    conn.execute(text(f"SET LOCAL ROLE {role}"))
                    values = [r[0] for r in conn.execute(text(sql)).all()]
                    conn.rollback()
                col.value_samples = values if _acceptable(values) else []
                changed = True
    if changed:
        db.commit()
