"""모든 응답에 브라우저 보안 헤더를 붙이는 순수 ASGI 미들웨어 (ADR 0015).

BaseHTTPMiddleware 대신 순수 ASGI 로 작성해 스트리밍 응답(CSV/XLSX 내보내기)을 버퍼링하지 않는다.
"""

from starlette.types import ASGIApp, Message, Receive, Scope, Send

# SPA 는 같은 origin 의 번들만 쓴다. 스크립트는 'self' 만 허용(인라인·eval 금지)해 XSS 영향을 줄인다.
# style-src 의 'unsafe-inline' 은 Recharts 등이 style 속성을 쓰기 때문(스타일은 스크립트 실행 경로가 아님).
CSP = "; ".join(
    [
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data: blob:",
        "font-src 'self' data:",
        "connect-src 'self'",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ]
)

BASE_HEADERS: list[tuple[bytes, bytes]] = [
    (b"content-security-policy", CSP.encode()),
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    (b"referrer-policy", b"strict-origin-when-cross-origin"),
    (b"permissions-policy", b"camera=(), microphone=(), geolocation=(), payment=()"),
    (b"cross-origin-opener-policy", b"same-origin"),
]
# HTTPS 로만 서비스하는 운영에서만. 개발(http://localhost)에 붙이면 브라우저가 기억해 불편을 준다.
HSTS = (b"strict-transport-security", b"max-age=31536000; includeSubDomains")


class SecurityHeadersMiddleware:
    def __init__(self, app: ASGIApp, hsts: bool = False) -> None:
        self.app = app
        self.headers = BASE_HEADERS + ([HSTS] if hsts else [])
        self.names = {name for name, _ in self.headers}

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                # 라우트가 직접 지정한 같은 이름의 헤더는 교체한다(정책을 한곳에서 관리).
                # 단 CSP 는 라우트 값을 유지한다: 보고서 HTML 내보내기처럼 더 엄격한 정책(default-src 'none')을 쓰는 응답이 있다.
                original = message.get("headers", [])
                route_csp = any(k.lower() == b"content-security-policy" for k, _ in original)
                kept = [
                    (k, v)
                    for k, v in original
                    if k.lower() not in self.names or (route_csp and k.lower() == b"content-security-policy")
                ]
                add = [(k, v) for k, v in self.headers if not (route_csp and k == b"content-security-policy")]
                message["headers"] = kept + add
            await send(message)

        await self.app(scope, receive, send_with_headers)
