"""Redis 레이트리밋 테스트 (실제 Redis, 테스트 전용 DB 15)."""

import json

import pytest
import redis

from app.core import rate_limit
from app.core.config import get_settings
from app.core.errors import AppError
from app.llm import get_llm_provider
from app.llm.fake import RoutedFakeProvider
from app.main import app

PW = "correct-horse-1"


def signup(c, email="a@example.com"):
    return c.post("/api/v1/auth/register", json={"email": email, "password": PW})


@pytest.fixture
def limits(monkeypatch):
    def set_(**kw):
        for k, v in kw.items():
            monkeypatch.setattr(get_settings(), k, v)

    return set_


def test_register_limited_per_ip(client, limits):
    limits(rl_register_per_min=3)
    codes = [signup(client, f"u{i}@example.com").status_code for i in range(5)]
    assert codes == [201, 201, 201, 429, 429]
    r = signup(client, "later@example.com")
    assert r.json()["error"]["code"] == "RATE_LIMITED"
    assert 1 <= int(r.headers["retry-after"]) <= 60


def test_login_limited_even_with_valid_credentials(client, client_factory, limits):
    signup(client)
    limits(rl_login_per_min=2)
    c = client_factory()
    codes = [
        c.post("/api/v1/auth/login", json={"email": "a@example.com", "password": PW}).status_code for _ in range(3)
    ]
    assert codes == [200, 200, 429]


def test_query_limited_per_user_and_isolated(client, client_factory, limits):
    signup(client)
    ws = client.post("/api/v1/workspaces", json={"name": "W"}).json()["id"]
    client.post(f"/api/v1/workspaces/{ws}/data-sources/sample")
    limits(rl_query_per_min=2)
    p = RoutedFakeProvider(
        [json.dumps({"sql": "SELECT 1 AS x", "explanation": "e", "clarification": None})] * 5,
        json.dumps({"intent": "simple"}), json.dumps({"insight": "i"}),
    )  # fmt: skip
    app.dependency_overrides[get_llm_provider] = lambda: p
    try:
        q = lambda c: c.post(f"/api/v1/workspaces/{ws}/query", json={"question": "q"}).status_code  # noqa: E731
        assert [q(client), q(client), q(client)] == [200, 200, 429]
        assert len(p.sql_calls) == 2  # 429 요청은 LLM 을 호출하지 않았다
        other = client_factory()
        signup(other, "b@example.com")
        ws2 = other.post("/api/v1/workspaces", json={"name": "W"}).json()["id"]
        other.post(f"/api/v1/workspaces/{ws2}/data-sources/sample")
        assert other.post(f"/api/v1/workspaces/{ws2}/query", json={"question": "q"}).status_code == 200
    finally:
        app.dependency_overrides.pop(get_llm_provider, None)


def test_unauthenticated_gets_401_not_429(client, limits):
    limits(rl_query_per_min=1)
    for _ in range(3):
        assert (
            client.post(
                "/api/v1/workspaces/00000000-0000-0000-0000-000000000000/query", json={"question": "q"}
            ).status_code
            == 401
        )


def test_upload_limited_per_user(client, limits):
    signup(client)
    ws = client.post("/api/v1/workspaces", json={"name": "W"}).json()["id"]
    limits(rl_upload_per_min=1)

    def up() -> int:
        url = f"/api/v1/workspaces/{ws}/data-sources/upload?filename=a.csv"
        return client.post(url, content=b"a,b\n1,2\n").status_code

    assert up() == 201
    assert up() == 429


def test_disabled_flag(client, limits):
    limits(rl_register_per_min=1, rate_limit_enabled=False)
    assert [signup(client, f"u{i}@example.com").status_code for i in range(3)] == [201] * 3


def test_fail_open_when_redis_is_down(client, limits, monkeypatch):
    limits(rl_register_per_min=1)
    dead = redis.Redis(host="127.0.0.1", port=1, socket_connect_timeout=0.2, socket_timeout=0.2)
    monkeypatch.setattr(rate_limit, "get_redis", lambda: dead)
    assert [signup(client, f"u{i}@example.com").status_code for i in range(3)] == [201] * 3


def test_window_resets():
    rate_limit.check("t", "x", 1, now=1000.0)
    with pytest.raises(AppError) as e:
        rate_limit.check("t", "x", 1, now=1001.0)
    assert e.value.status_code == 429
    rate_limit.check("t", "x", 1, now=1000.0 + 61)  # 다음 윈도


def test_keys_hold_no_personal_data(client, limits):
    signup(client, "secret.person@example.com")
    keys = [k.decode() for k in rate_limit.get_redis().keys("rl:*")]
    assert keys and all("@" not in k and "secret" not in k for k in keys)
