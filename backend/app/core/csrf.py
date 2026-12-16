from collections.abc import Awaitable, Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.core.errors import error_body

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


class OriginCheckMiddleware(BaseHTTPMiddleware):
    """변경 요청에 Origin 헤더가 있고 허용 목록에 없으면 403.
    Origin이 없으면(비브라우저 클라이언트) 허용한다."""

    def __init__(self, app, allowed_origins: list[str]) -> None:
        super().__init__(app)
        self.allowed = set(allowed_origins)

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if request.method not in SAFE_METHODS:
            origin = request.headers.get("origin")
            if origin is not None and origin not in self.allowed:
                return JSONResponse(
                    status_code=403,
                    content=error_body("CSRF_ORIGIN_DENIED", "허용되지 않은 요청 출처입니다."),
                )
        return await call_next(request)
