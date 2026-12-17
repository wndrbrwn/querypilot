import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import (
    DUMMY_HASH,
    create_access_token,
    hash_password,
    needs_rehash,
    verify_password,
)
from app.models.auth_session import AuthSession
from app.models.user import User
from app.repositories import user_repository


def _invalid_credentials() -> AppError:
    return AppError(401, "INVALID_CREDENTIALS", "이메일 또는 비밀번호가 올바르지 않습니다.")


def register(db: Session, email: str, password: str) -> User:
    if user_repository.get_by_email(db, email) is not None:
        raise AppError(409, "EMAIL_ALREADY_REGISTERED", "이미 가입된 이메일입니다.")
    try:
        user = user_repository.create(db, email, hash_password(password))
        db.commit()
    except IntegrityError:  # 동시 가입 경쟁
        db.rollback()
        raise AppError(409, "EMAIL_ALREADY_REGISTERED", "이미 가입된 이메일입니다.") from None
    return user


def login(db: Session, email: str, password: str, settings: Settings) -> User:
    now = datetime.now(timezone.utc)
    user = user_repository.get_by_email_for_update(db, email)

    # 없는 계정 / 비활성 / 잠금: 더미 해시 검증으로 응답 시간을 맞추고 동일한 오류 반환
    if user is None or not user.is_active or (user.locked_until and user.locked_until > now):
        verify_password(DUMMY_HASH, password)
        db.rollback()
        raise _invalid_credentials()

    if not verify_password(user.password_hash, password):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= settings.login_max_attempts:
            user.locked_until = now + timedelta(minutes=settings.login_lockout_minutes)
            user.failed_login_attempts = 0
        db.commit()
        raise _invalid_credentials()

    user.failed_login_attempts = 0
    user.locked_until = None
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    db.commit()
    return user


def start_session(db: Session, user: User, settings: Settings) -> str:
    """세션 행을 만들고 그 id 를 jti 로 가진 토큰을 발급한다. 만료된 이전 세션은 함께 정리한다."""
    now = datetime.now(timezone.utc)
    db.execute(delete(AuthSession).where(AuthSession.user_id == user.id, AuthSession.expires_at < now))
    session = AuthSession(
        user_id=user.id, expires_at=now + timedelta(minutes=settings.access_token_expire_minutes)
    )
    db.add(session)
    db.commit()
    return create_access_token(
        user.id,
        settings.jwt_secret_key.get_secret_value(),
        settings.access_token_expire_minutes,
        now=now,
        jti=session.id,
    )


def revoke_session(db: Session, session_id: uuid.UUID) -> None:
    db.execute(
        update(AuthSession)
        .where(AuthSession.id == session_id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=func.now())
    )
    db.commit()


def revoke_all_sessions(db: Session, user_id: uuid.UUID) -> None:
    db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=func.now())
    )
    db.commit()


def find_valid_session(db: Session, session_id: uuid.UUID, user_id: uuid.UUID) -> bool:
    now = datetime.now(timezone.utc)
    return (
        db.scalar(
            select(AuthSession.id).where(
                AuthSession.id == session_id,
                AuthSession.user_id == user_id,
                AuthSession.revoked_at.is_(None),
                AuthSession.expires_at > now,
            )
        )
        is not None
    )
