from fastapi import APIRouter, Depends, Request, Response

from app.api.cookies import clear_auth_cookie, set_auth_cookie
from app.api.deps import AppSettings, CurrentSession, CurrentUser, DbSession
from app.core.rate_limit import limit_by_ip
from app.core.security import decode_claims
from app.schemas.auth import LoginRequest, RegisterRequest, UserResponse
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=201,
    dependencies=[Depends(limit_by_ip("register"))],
)
def register(body: RegisterRequest, response: Response, db: DbSession, settings: AppSettings):
    user = auth_service.register(db, body.email, body.password)
    set_auth_cookie(response, auth_service.start_session(db, user, settings), settings)
    return user


@router.post(
    "/login", response_model=UserResponse, dependencies=[Depends(limit_by_ip("login"))]
)
def login(body: LoginRequest, response: Response, db: DbSession, settings: AppSettings):
    user = auth_service.login(db, body.email, body.password, settings)
    set_auth_cookie(response, auth_service.start_session(db, user, settings), settings)
    return user


@router.post("/logout", status_code=204)
def logout(request: Request, db: DbSession, settings: AppSettings) -> Response:
    """현재 세션을 서버에서 폐기한다. 인증이 없거나 이미 무효여도 쿠키는 지우고 204."""
    token = request.cookies.get(settings.auth_cookie_name)
    claims = decode_claims(token, settings.jwt_secret_key.get_secret_value()) if token else None
    if claims and claims[1]:
        auth_service.revoke_session(db, claims[1])
    response = Response(status_code=204)
    clear_auth_cookie(response, settings)
    return response


@router.post("/logout-all", status_code=204)
def logout_all(session: CurrentSession, db: DbSession, settings: AppSettings) -> Response:
    """이 사용자의 모든 기기 세션을 폐기한다."""
    auth_service.revoke_all_sessions(db, session[0].id)
    response = Response(status_code=204)
    clear_auth_cookie(response, settings)
    return response


@router.get("/me", response_model=UserResponse)
def me(user: CurrentUser):
    return user
