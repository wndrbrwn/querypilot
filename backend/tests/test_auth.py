from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.models.user import User

PW = "correct-horse-1"


def register(client, email="a@example.com", password=PW, **kw):
    return client.post("/api/v1/auth/register", json={"email": email, "password": password}, **kw)


def login(client, email="a@example.com", password=PW):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def test_register_sets_cookie(client):
    r = register(client, email="A@Example.com")
    assert r.status_code == 201
    assert r.json()["email"] == "a@example.com"
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert client.get("/api/v1/auth/me").status_code == 200


def test_register_duplicate(client):
    register(client)
    r = register(client, email="A@EXAMPLE.com")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "EMAIL_ALREADY_REGISTERED"


def test_register_validation(client):
    assert register(client, password="short").status_code == 422
    assert register(client, email="not-an-email").status_code == 422


def test_password_stored_as_argon2(client, db_session):
    register(client)
    user = db_session.scalar(select(User))
    assert user.password_hash.startswith("$argon2")


def test_login_me_logout(client_factory):
    c = client_factory()
    register(c)
    c2 = client_factory()
    assert c2.get("/api/v1/auth/me").status_code == 401
    assert login(c2).status_code == 200
    assert c2.get("/api/v1/auth/me").json()["email"] == "a@example.com"
    assert c2.post("/api/v1/auth/logout").status_code == 204
    assert c2.get("/api/v1/auth/me").status_code == 401


def test_identical_error_for_unknown_and_wrong_password(client):
    register(client)
    a = login(client, password="wrong-password-1")
    b = login(client, email="nobody@example.com")
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json()
    assert a.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_lockout_and_recovery(client, db_session):
    register(client)
    for _ in range(5):
        assert login(client, password="wrong-password-1").status_code == 401
    locked = login(client)  # 올바른 비밀번호도 잠금 중에는 동일한 401
    assert locked.status_code == 401
    assert locked.json()["error"]["code"] == "INVALID_CREDENTIALS"

    user = db_session.scalar(select(User))
    user.locked_until = datetime.now(timezone.utc) - timedelta(minutes=1)
    db_session.commit()
    assert login(client).status_code == 200


def test_failed_counter_resets_on_success(client, db_session):
    register(client)
    for _ in range(3):
        login(client, password="wrong-password-1")
    assert login(client).status_code == 200
    db_session.expire_all()
    assert db_session.scalar(select(User)).failed_login_attempts == 0


def test_forged_token_rejected(client):
    client.cookies.set("qp_access_token", "abc.def.ghi")
    assert client.get("/api/v1/auth/me").status_code == 401


def test_disallowed_origin_blocked(client):
    r = register(client, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "CSRF_ORIGIN_DENIED"


def test_allowed_origin_ok(client):
    assert register(client, headers={"Origin": "http://localhost:5173"}).status_code == 201
