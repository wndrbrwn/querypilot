import pytest
from pydantic import ValidationError

from app.core.config import Settings

JWT = "k" * 32


def _set_env(monkeypatch):
    # conftest 가 전역으로 설정한 값을 제거해 기본값을 검증합니다.
    for key in ("POSTGRES_HOST", "POSTGRES_PORT", "POSTGRES_APP_DB", "POSTGRES_ANALYTICS_DB", "APP_ENV"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("POSTGRES_USER", "tester")
    monkeypatch.setenv("POSTGRES_PASSWORD", "p@ss/word:1")
    monkeypatch.setenv("JWT_SECRET_KEY", JWT)


def test_database_urls_are_separate(monkeypatch):
    _set_env(monkeypatch)
    settings = Settings()
    assert settings.app_database_url.drivername == "postgresql+psycopg"
    assert settings.app_database_url.database == "querypilot_app"
    assert settings.analytics_database_url.database == "querypilot_analytics"


def test_password_is_not_exposed_in_repr(monkeypatch):
    _set_env(monkeypatch)
    settings = Settings()
    assert "p@ss/word:1" not in repr(settings)
    assert "p@ss/word:1" not in str(settings.app_database_url)  # 기본 출력은 마스킹됨
    assert JWT not in repr(settings)


def test_missing_password_raises(monkeypatch):
    _set_env(monkeypatch)
    monkeypatch.delenv("POSTGRES_PASSWORD", raising=False)
    with pytest.raises(ValidationError):
        Settings()


def test_missing_jwt_key_raises(monkeypatch):
    _set_env(monkeypatch)
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    with pytest.raises(ValidationError):
        Settings()


def test_short_jwt_key_rejected(monkeypatch):
    _set_env(monkeypatch)
    monkeypatch.setenv("JWT_SECRET_KEY", "change-me-jwt")
    with pytest.raises(ValidationError):
        Settings()


def test_reader_url_uses_reader_role_on_analytics_db(monkeypatch):
    _set_env(monkeypatch)
    monkeypatch.setenv("QUERY_READER_USER", "query_reader")
    monkeypatch.setenv("QUERY_READER_PASSWORD", "r" * 20)
    url = Settings().reader_database_url
    assert url.username == "query_reader"
    assert url.database == "querypilot_analytics"
    assert "r" * 20 not in str(url)  # 기본 출력은 비밀번호를 마스킹


@pytest.mark.parametrize("value", ["short", "change-me-reader-password"])
def test_weak_or_placeholder_reader_password_rejected(monkeypatch, value):
    _set_env(monkeypatch)
    monkeypatch.setenv("QUERY_READER_PASSWORD", value)
    with pytest.raises(ValidationError):
        Settings()


def test_missing_reader_password_raises(monkeypatch):
    _set_env(monkeypatch)
    monkeypatch.delenv("QUERY_READER_PASSWORD", raising=False)
    with pytest.raises(ValidationError):
        Settings()


def test_cookie_secure_only_in_production(monkeypatch):
    _set_env(monkeypatch)
    assert Settings().cookie_secure is False
    monkeypatch.setenv("APP_ENV", "production")
    assert Settings().cookie_secure is True


def test_sslmode_is_applied_to_all_database_urls(monkeypatch):
    _set_env(monkeypatch)
    monkeypatch.setenv("POSTGRES_SSLMODE", "require")
    monkeypatch.setenv("QUERY_READER_PASSWORD", "r" * 16)
    s = Settings()
    for url in (s.app_database_url, s.analytics_database_url, s.reader_database_url):
        assert url.query == {"sslmode": "require"}


def test_sslmode_defaults_to_driver_default(monkeypatch):
    _set_env(monkeypatch)
    monkeypatch.delenv("POSTGRES_SSLMODE", raising=False)
    assert Settings().app_database_url.query == {}
