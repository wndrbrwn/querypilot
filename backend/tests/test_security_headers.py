"""보안 헤더(ADR 0015): 모든 응답(성공·오류·CSRF 거부)에 붙고, HSTS 는 운영에서만."""

from fastapi import FastAPI
from fastapi.responses import Response
from fastapi.testclient import TestClient

from app.core.security_headers import SecurityHeadersMiddleware


def test_headers_on_success_error_and_csrf_responses(client):
    responses = [
        client.get("/health"),
        client.get("/api/v1/auth/me"),  # 401
        client.post("/api/v1/auth/login", json={}, headers={"Origin": "https://evil.example"}),  # 403 CSRF
    ]
    assert [r.status_code for r in responses] == [200, 401, 403]
    for r in responses:
        csp = r.headers["content-security-policy"]
        assert "script-src 'self'" in csp and "frame-ancestors 'none'" in csp and "unsafe-eval" not in csp
        assert r.headers["x-content-type-options"] == "nosniff"
        assert r.headers["x-frame-options"] == "DENY"
        assert "strict-transport-security" not in r.headers  # 테스트(APP_ENV=test)는 운영이 아님


def _app(hsts: bool) -> TestClient:
    app = FastAPI()

    @app.get("/x")
    def x():
        # 라우트가 약한 값을 지정해도 미들웨어 정책으로 교체된다
        return Response("ok", headers={"X-Frame-Options": "ALLOWALL"})

    @app.get("/strict")
    def strict():
        return Response("ok", headers={"Content-Security-Policy": "default-src 'none'"})

    app.add_middleware(SecurityHeadersMiddleware, hsts=hsts)
    return TestClient(app)


def test_hsts_only_when_enabled_and_route_headers_are_overridden():
    r = _app(hsts=True).get("/x")
    assert r.headers["strict-transport-security"].startswith("max-age=31536000")
    assert r.headers.get_list("x-frame-options") == ["DENY"]
    assert "strict-transport-security" not in _app(hsts=False).get("/x").headers


def test_route_specific_csp_is_kept():
    # 보고서 HTML 내보내기처럼 라우트가 더 엄격한 CSP 를 지정하면 덮어쓰지 않는다
    r = _app(hsts=False).get("/strict")
    assert r.headers.get_list("content-security-policy") == ["default-src 'none'"]
    assert r.headers["x-content-type-options"] == "nosniff"
