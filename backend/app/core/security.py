import uuid
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

JWT_ALGORITHM = "HS256"

_hasher = PasswordHasher()

# 존재하지 않는 계정에도 동일한 비용의 해시 검증을 수행하기 위한 더미 해시
DUMMY_HASH = _hasher.hash("querypilot-dummy-password")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


def create_access_token(
    user_id: uuid.UUID,
    secret: str,
    expires_minutes: int,
    now: datetime | None = None,
    jti: uuid.UUID | None = None,
) -> str:
    issued = now or datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "iat": issued,
        "exp": issued + timedelta(minutes=expires_minutes),
    }
    if jti is not None:
        payload["jti"] = str(jti)
    return jwt.encode(payload, secret, algorithm=JWT_ALGORITHM)


def decode_claims(token: str, secret: str) -> tuple[uuid.UUID, uuid.UUID | None] | None:
    """유효하면 (user_id, jti), 아니면 None. 알고리즘은 HS256으로 고정(alg=none 거부)."""
    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["exp", "iat", "sub"]},
        )
        jti = payload.get("jti")
        return uuid.UUID(payload["sub"]), (uuid.UUID(jti) if jti else None)
    except (jwt.PyJWTError, ValueError, KeyError):
        return None


def decode_access_token(token: str, secret: str) -> uuid.UUID | None:
    claims = decode_claims(token, secret)
    return claims[0] if claims else None
