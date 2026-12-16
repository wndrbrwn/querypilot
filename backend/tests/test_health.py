from fastapi.testclient import TestClient

from app.main import app
from app.schemas.health import DbHealthResponse

client = TestClient(app)


def test_health_returns_ok():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_db_ok(monkeypatch):
    monkeypatch.setattr(
        "app.api.health.check_databases",
        lambda: DbHealthResponse(status="ok", app_db=True, analytics_db=True),
    )
    response = client.get("/health/db")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "app_db": True, "analytics_db": True}


def test_health_db_degraded_returns_503(monkeypatch):
    monkeypatch.setattr(
        "app.api.health.check_databases",
        lambda: DbHealthResponse(status="degraded", app_db=True, analytics_db=False),
    )
    response = client.get("/health/db")
    assert response.status_code == 503
    assert response.json()["analytics_db"] is False
