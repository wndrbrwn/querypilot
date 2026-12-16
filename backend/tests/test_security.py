import uuid
from datetime import datetime, timedelta, timezone

import jwt

from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    needs_rehash,
    verify_password,
)

SECRET = "t" * 40


def test_hash_and_verify():
    h = hash_password("correct-horse-1")
    assert h.startswith("$argon2")
    assert verify_password(h, "correct-horse-1")
    assert not verify_password(h, "wrong")
    assert not needs_rehash(h)


def test_verify_garbage_hash_is_false():
    assert not verify_password("not-a-hash", "x")


def test_token_roundtrip():
    uid = uuid.uuid4()
    assert decode_access_token(create_access_token(uid, SECRET, 5), SECRET) == uid


def test_expired_token():
    past = datetime.now(timezone.utc) - timedelta(hours=2)
    token = create_access_token(uuid.uuid4(), SECRET, 1, now=past)
    assert decode_access_token(token, SECRET) is None


def test_wrong_key():
    token = create_access_token(uuid.uuid4(), SECRET, 5)
    assert decode_access_token(token, "x" * 40) is None


def test_alg_none_rejected():
    now = datetime.now(timezone.utc)
    payload = {"sub": str(uuid.uuid4()), "iat": now, "exp": now + timedelta(minutes=5)}
    token = jwt.encode(payload, None, algorithm="none")
    assert decode_access_token(token, SECRET) is None


def test_garbage_token():
    assert decode_access_token("abc.def.ghi", SECRET) is None
