"""서버 측 세션 무효화 테스트."""

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update

from app.core.config import get_settings
from app.core.security import create_access_token
from app.models.auth_session import AuthSession
from app.models.user import User

PW = "correct-horse-1"
COOKIE = "qp_access_token"


def signup(c, email="a@example.com"):
    r = c.post("/api/v1/auth/register", json={"email": email, "password": PW})
    assert r.status_code == 201
    return r


def login(c, email="a@example.com"):
    r = c.post("/api/v1/auth/login", json={"email": email, "password": PW})
    assert r.status_code == 200
    return r


def with_cookie(factory, token):
    c = factory()
    c.cookies.set(COOKIE, token)
    return c


def test_logout_revokes_token_server_side(client, client_factory):
    signup(client)
    stolen = client.cookies.get(COOKIE)
    assert client.get("/api/v1/auth/me").status_code == 200
    assert client.post("/api/v1/auth/logout").status_code == 204
    # 쿠키를 지운 것과 별개로, 이미 복사해 둔 토큰도 더 이상 통하지 않는다
    assert with_cookie(client_factory, stolen).get("/api/v1/auth/me").status_code == 401


def test_logout_only_ends_current_session(client, client_factory):
    signup(client)
    other = client_factory()
    login(other)
    assert client.post("/api/v1/auth/logout").status_code == 204
    assert other.get("/api/v1/auth/me").status_code == 200  # 다른 기기는 유지


def test_logout_all_ends_every_session(client, client_factory):
    signup(client)
    other = client_factory()
    login(other)
    assert client.post("/api/v1/auth/logout-all").status_code == 204
    assert other.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/auth/me").status_code == 401
    # 다시 로그인하면 새 세션으로 정상 사용
    login(other)
    assert other.get("/api/v1/auth/me").status_code == 200


def test_logout_all_requires_auth(client):
    assert client.post("/api/v1/auth/logout-all").status_code == 401


def test_logout_without_cookie_is_204(client):
    assert client.post("/api/v1/auth/logout").status_code == 204


def test_token_without_jti_is_rejected(client, client_factory, db_session):
    signup(client)
    uid = db_session.scalar(select(User.id))
    s = get_settings()
    legacy = create_access_token(uid, s.jwt_secret_key.get_secret_value(), 5)  # 서명은 유효
    assert with_cookie(client_factory, legacy).get("/api/v1/auth/me").status_code == 401


def test_token_with_unknown_session_is_rejected(client, client_factory, db_session):
    signup(client)
    uid = db_session.scalar(select(User.id))
    s = get_settings()
    forged = create_access_token(uid, s.jwt_secret_key.get_secret_value(), 5, jti=uuid.uuid4())
    assert with_cookie(client_factory, forged).get("/api/v1/auth/me").status_code == 401


def test_session_of_another_user_cannot_be_borrowed(client, client_factory, db_session):
    signup(client, "a@example.com")
    b = client_factory()
    signup(b, "b@example.com")
    a_id = db_session.scalar(select(User.id).where(User.email == "a@example.com"))
    b_session = db_session.scalar(
        select(AuthSession.id).join(User, User.id == AuthSession.user_id).where(User.email == "b@example.com")
    )
    s = get_settings()
    mixed = create_access_token(a_id, s.jwt_secret_key.get_secret_value(), 5, jti=b_session)
    assert with_cookie(client_factory, mixed).get("/api/v1/auth/me").status_code == 401


def test_expired_session_row_is_rejected(client, db_session):
    signup(client)
    db_session.execute(update(AuthSession).values(expires_at=datetime.now(timezone.utc) - timedelta(seconds=1)))
    db_session.commit()
    assert client.get("/api/v1/auth/me").status_code == 401


def test_deactivated_user_loses_access_immediately(client, db_session):
    signup(client)
    db_session.execute(update(User).values(is_active=False))
    db_session.commit()
    assert client.get("/api/v1/auth/me").status_code == 401


def test_login_cleans_up_expired_sessions(client_factory, db_session):
    c = client_factory()
    signup(c)
    db_session.execute(update(AuthSession).values(expires_at=datetime.now(timezone.utc) - timedelta(days=1)))
    db_session.commit()
    login(client_factory())
    rows = list(db_session.scalars(select(AuthSession)))
    assert len(rows) == 1 and rows[0].expires_at > datetime.now(timezone.utc)
