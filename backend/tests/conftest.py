"""테스트 설정. 반드시 앱 모듈을 import 하기 전에 환경변수를 덮어씁니다.

실제 PostgreSQL의 별도 DB(querypilot_test, querypilot_analytics_test)를 사용하며,
이름이 `_test` 로 끝나지 않으면 즉시 중단합니다.
"""

import os
import re
from pathlib import Path

os.environ["APP_ENV"] = "test"
os.environ["POSTGRES_APP_DB"] = "querypilot_test"
os.environ["POSTGRES_ANALYTICS_DB"] = "querypilot_analytics_test"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-" + "x" * 32
# 같은 클러스터의 개발 서버 query_reader 와 비밀번호가 충돌하지 않도록 롤 이름을 분리합니다.
os.environ["LLM_API_KEY"] = ""  # 실제 키가 테스트로 새어 들어가지 않도록
os.environ["REDIS_DB"] = "15"  # 개발 데이터(db 0)와 분리. 테스트마다 flush 하므로 15 가 아니면 중단
os.environ["QUERY_READER_USER"] = "query_reader_test"
os.environ["QUERY_READER_PASSWORD"] = "test-reader-password-" + "y" * 16

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.db.reader_role import ensure_query_reader  # noqa: E402
from app.db.session import (  # noqa: E402
    get_analytics_engine,
    get_app_engine,
    get_reader_engine,
    get_session_factory,
)
from app.main import app  # noqa: E402

BACKEND_DIR = Path(__file__).resolve().parents[1]
WS_SCHEMA_RE = re.compile(r"ws_[0-9a-f]{32}")


def _ensure_safe_test_dbs() -> tuple[str, str]:
    s = get_settings()
    for name in (s.postgres_app_db, s.postgres_analytics_db):
        if not name.endswith("_test"):
            pytest.exit(f"안전장치: 테스트 DB 이름이 _test 로 끝나야 합니다 (현재: {name})", returncode=2)
    return s.postgres_app_db, s.postgres_analytics_db


@pytest.fixture(scope="session", autouse=True)
def _prepare_database():
    names = _ensure_safe_test_dbs()
    admin = create_engine(
        get_settings().app_database_url.set(database="postgres"), isolation_level="AUTOCOMMIT"
    )
    with admin.connect() as conn:
        for name in names:
            exists = conn.scalar(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": name})
            if not exists:
                conn.execute(text(f'CREATE DATABASE "{name}"'))
    admin.dispose()

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    command.upgrade(cfg, "head")
    ensure_query_reader(get_analytics_engine(), get_settings())
    yield
    get_app_engine().dispose()
    get_analytics_engine().dispose()
    get_reader_engine().dispose()


def _drop_workspace_schemas() -> None:
    with get_analytics_engine().begin() as conn:
        for (schema,) in conn.execute(text("SELECT nspname FROM pg_namespace")).all():
            if WS_SCHEMA_RE.fullmatch(schema):
                conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))


@pytest.fixture(autouse=True)
def _clean_databases(_prepare_database):
    _ensure_safe_test_dbs()
    with get_app_engine().begin() as conn:
        conn.execute(
            text(
                "TRUNCATE users, auth_sessions, workspaces, workspace_members, "
                "data_sources, source_tables, source_columns, uploads, query_runs, llm_calls CASCADE"
            )
        )
    _drop_workspace_schemas()
    yield
    _drop_workspace_schemas()


@pytest.fixture(autouse=True)
def _clean_redis():
    """레이트리밋 카운터가 테스트 사이에 새지 않도록 비운다 (테스트 전용 DB 15 에서만)."""
    import redis

    from app.core.rate_limit import get_redis

    r = get_redis()
    assert get_settings().redis_db == 15
    try:
        r.flushdb()
    except redis.RedisError:
        pass  # Redis 없이도 나머지 테스트는 돌고, 레이트리밋 테스트만 실패한다
    yield


@pytest.fixture
def engine():
    return get_app_engine()


@pytest.fixture
def analytics_engine():
    return get_analytics_engine()


@pytest.fixture
def reader_engine():
    return get_reader_engine()


@pytest.fixture
def db_session():
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client_factory():
    """쿠키 저장소가 서로 독립된 클라이언트를 여러 개 만들 때 사용합니다."""
    clients: list[TestClient] = []

    def make() -> TestClient:
        c = TestClient(app)
        clients.append(c)
        return c

    yield make
    for c in clients:
        c.close()


@pytest.fixture
def client(client_factory):
    return client_factory()
