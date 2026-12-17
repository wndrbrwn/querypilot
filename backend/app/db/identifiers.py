"""분석 DB에 동적으로 들어가는 식별자(schema/table/column) 검증.

값이 아니라 식별자는 파라미터 바인딩이 불가능하므로, 엄격한 화이트리스트 정규식을 통과한 것만 따옴표로 감싸 사용합니다.
"""

import re

_IDENT_RE = re.compile(r"[a-z_][a-z0-9_]{0,62}")


def quote_ident(name: str) -> str:
    if not _IDENT_RE.fullmatch(name):
        raise ValueError(f"허용되지 않는 식별자: {name!r}")
    return f'"{name}"'
