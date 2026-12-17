from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.db.identifiers import quote_ident


def drop_tables(engine: Engine, schema: str, physical_names: list[str]) -> None:
    """분석 DB 테이블 삭제(FK 순서와 무관하게 CASCADE). 존재하지 않아도 오류 없음."""
    s = quote_ident(schema)
    with engine.begin() as conn:
        for name in physical_names:
            conn.execute(text(f"DROP TABLE IF EXISTS {s}.{quote_ident(name)} CASCADE"))
