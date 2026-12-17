from sqlalchemy import create_engine

from app.core.config import get_settings
from app.db.bootstrap import ensure_analytics_database


def _drop(settings, name):
    engine = create_engine(settings.app_database_url, isolation_level="AUTOCOMMIT")
    with engine.connect() as conn:
        conn.exec_driver_sql(f'DROP DATABASE IF EXISTS "{name}"')
    engine.dispose()


def test_existing_analytics_database_is_left_alone():
    # conftest 가 만든 분석 테스트 DB 가 이미 있으므로 아무것도 하지 않아야 한다
    assert ensure_analytics_database(get_settings()) is False


def test_missing_analytics_database_is_created_once():
    settings = get_settings()
    name = "querypilot_bootstrap_probe_test"  # 안전장치: _test 접미사
    probe = settings.model_copy(update={"postgres_analytics_db": name})
    _drop(settings, name)
    try:
        assert ensure_analytics_database(probe) is True
        assert ensure_analytics_database(probe) is False
    finally:
        _drop(settings, name)
