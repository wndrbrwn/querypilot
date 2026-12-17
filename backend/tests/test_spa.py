"""운영 이미지의 정적 프론트 서빙(app.core.spa). 별도 FastAPI 앱에 붙여 검증한다."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.errors import register_error_handlers
from app.core.spa import mount_spa


@pytest.fixture
def spa_client(tmp_path):
    static = tmp_path / "static"
    (static / "assets").mkdir(parents=True)
    (static / "index.html").write_text("<html>INDEX</html>", encoding="utf-8")
    (static / "assets" / "app-abc.js").write_text("console.log(1)", encoding="utf-8")
    (static / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("SECRET", encoding="utf-8")  # 정적 루트 밖

    app = FastAPI()
    register_error_handlers(app)

    @app.get("/api/v1/ping")
    def ping():
        return {"ok": True}

    mount_spa(app, static)
    return TestClient(app)


def test_client_routes_fall_back_to_index(spa_client):
    for path in ("/", "/workspaces", "/workspaces/123/ask"):
        r = spa_client.get(path)
        assert r.status_code == 200 and "INDEX" in r.text
        assert r.headers["cache-control"] == "no-cache"


def test_static_files_and_assets_are_served(spa_client):
    assert spa_client.get("/assets/app-abc.js").text == "console.log(1)"
    assert spa_client.get("/favicon.svg").text == "<svg/>"


def test_api_routes_win_and_unknown_api_is_json_404(spa_client):
    assert spa_client.get("/api/v1/ping").json() == {"ok": True}
    for path in ("/api/v1/nope", "/api", "/health/nope"):
        r = spa_client.get(path)
        assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"


@pytest.mark.parametrize("path", ["/../secret.txt", "/%2e%2e/secret.txt", "/assets/../../secret.txt"])
def test_path_traversal_never_leaves_static_root(spa_client, path):
    r = spa_client.get(path)
    assert "SECRET" not in r.text


def test_missing_index_fails_fast(tmp_path):
    with pytest.raises(RuntimeError):
        mount_spa(FastAPI(), tmp_path)
