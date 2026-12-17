from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.security import decode_access_token
from app.db.session import get_analytics_engine, get_db
from app.models.user import User
from app.repositories import user_repository

DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]
AnalyticsEngine = Annotated[Engine, Depends(get_analytics_engine)]


def get_current_user(request: Request, db: DbSession, settings: AppSettings) -> User:
    unauthorized = AppError(401, "NOT_AUTHENTICATED", "로그인이 필요합니다.")
    token = request.cookies.get(settings.auth_cookie_name)
    if not token:
        raise unauthorized
    user_id = decode_access_token(token, settings.jwt_secret_key.get_secret_value())
    if user_id is None:
        raise unauthorized
    user = user_repository.get_by_id(db, user_id)
    if user is None or not user.is_active:
        raise unauthorized
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
