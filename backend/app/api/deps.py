import uuid
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.security import decode_claims
from app.db.session import get_analytics_engine, get_db, release_connection
from app.models.user import User
from app.repositories import user_repository
from app.services import auth_service

DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]
AnalyticsEngine = Annotated[Engine, Depends(get_analytics_engine)]


def _not_authenticated() -> AppError:
    return AppError(401, "NOT_AUTHENTICATED", "로그인이 필요합니다.")


def get_current_session(
    request: Request, db: DbSession, settings: AppSettings
) -> tuple[User, uuid.UUID]:
    """쿠키 → 서명·만료 검증 → 서버 측 세션(폐기 여부) 확인 → 활성 사용자 확인."""
    token = request.cookies.get(settings.auth_cookie_name)
    if not token:
        raise _not_authenticated()
    claims = decode_claims(token, settings.jwt_secret_key.get_secret_value())
    if claims is None or claims[1] is None:  # jti 없는 이전 방식 토큰은 거부
        raise _not_authenticated()
    user_id, session_id = claims
    if not auth_service.find_valid_session(db, session_id, user_id):
        raise _not_authenticated()
    user = user_repository.get_by_id(db, user_id)
    if user is None or not user.is_active:
        raise _not_authenticated()
    release_connection(db)  # 본문 스레드를 기다리는 동안 연결을 잡지 않게
    return user, session_id


def get_current_user(session: Annotated[tuple[User, uuid.UUID], Depends(get_current_session)]) -> User:
    return session[0]


CurrentSession = Annotated[tuple[User, uuid.UUID], Depends(get_current_session)]
CurrentUser = Annotated[User, Depends(get_current_user)]
