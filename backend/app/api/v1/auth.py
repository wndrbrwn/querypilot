from fastapi import APIRouter, Response

from app.api.cookies import clear_auth_cookie, set_auth_cookie
from app.api.deps import AppSettings, CurrentUser, DbSession
from app.schemas.auth import LoginRequest, RegisterRequest, UserResponse
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserResponse, status_code=201)
def register(body: RegisterRequest, response: Response, db: DbSession, settings: AppSettings):
    user = auth_service.register(db, body.email, body.password)
    set_auth_cookie(response, auth_service.issue_token(user, settings), settings)
    return user


@router.post("/login", response_model=UserResponse)
def login(body: LoginRequest, response: Response, db: DbSession, settings: AppSettings):
    user = auth_service.login(db, body.email, body.password, settings)
    set_auth_cookie(response, auth_service.issue_token(user, settings), settings)
    return user


@router.post("/logout", status_code=204)
def logout(settings: AppSettings) -> Response:
    response = Response(status_code=204)
    clear_auth_cookie(response, settings)
    return response


@router.get("/me", response_model=UserResponse)
def me(user: CurrentUser):
    return user
