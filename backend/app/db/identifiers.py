"""분석 DB에 동적으로 들어가는 식별자(schema/table/column) 검증.

값이 아니라 식별자는 파라미터 바인딩이 불가능하므로, 엄격한 규칙을 통과한 것만 따옴표로 감싸 사용합니다.
규칙: 문자/밑줄로 시작, 문자·숫자·밑줄만 허용(유니코드 문자 포함), 소문자, UTF-8 63바이트 이하.
따옴표·공백·제어문자·NUL 은 단어 문자가 아니므로 모두 거부됩니다.
"""

import re

MAX_IDENT_BYTES = 63
_IDENT_RE = re.compile(r"[^\W\d]\w*")


def quote_ident(name: str) -> str:
    if (
        not _IDENT_RE.fullmatch(name)
        or name != name.lower()
        or len(name.encode("utf-8")) > MAX_IDENT_BYTES
    ):
        raise ValueError(f"허용되지 않는 식별자: {name!r}")
    return f'"{name}"'
