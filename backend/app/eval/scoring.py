"""결과 집합 비교. 컬럼 별칭·행 순서·숫자 표현 차이(Decimal/float)는 무시합니다."""

import datetime as dt
from decimal import Decimal
from typing import Any


def _norm(v: Any) -> Any:
    if v is None:
        return None
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float, Decimal)):
        return round(float(v), 2)
    if isinstance(v, (dt.date, dt.datetime)):
        return v.isoformat()
    return str(v).strip()


def normalize(rows: list[list[Any]]) -> list[tuple]:
    return sorted((tuple(_norm(c) for c in r) for r in rows), key=repr)


def results_match(gold: list[list[Any]], got: list[list[Any]]) -> bool:
    if len(gold) != len(got):
        return False
    if gold and len(gold[0]) != len(got[0]):
        return False
    return normalize(gold) == normalize(got)
