import pytest
from pydantic import ValidationError

from app.core.config import Settings


def _set_env(monkeypatch):
    monkeypatch.setenv("POSTGRES_USER", "tester")
    monkeypatch.setenv("POSTGRES_PASSWORD", "p@ss/word:1")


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


def test_missing_password_raises(monkeypatch):
    monkeypatch.setenv("POSTGRES_USER", "tester")
    monkeypatch.delenv("POSTGRES_PASSWORD", raising=False)
    with pytest.raises(ValidationError):
        Settings()
