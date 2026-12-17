"""운영 이미지에서 프론트 정적 빌드(index.html + assets)를 API 와 같은 origin 으로 서빙한다.

같은 origin 이라 httpOnly 쿠키·Origin 기반 CSRF 검사 구조를 그대로 쓰고 CORS 를 열 필요가 없다(ADR 0014).
API 라우터를 모두 등록한 뒤에 호출해야 한다(catch-all 경로가 마지막에 매칭되도록).
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.core.errors import AppError

_RESERVED = ("api", "health")  # 이 경로 아래의 없는 주소는 index.html 이 아니라 JSON 404


def mount_spa(app: FastAPI, static_dir: Path) -> None:
    root = static_dir.resolve()
    index = root / "index.html"
    if not index.is_file():
        raise RuntimeError(f"STATIC_DIR 에 index.html 이 없습니다: {root}")
    if (root / "assets").is_dir():
        # 해시가 붙은 파일명이라 장기 캐시해도 안전하다
        app.mount("/assets", StaticFiles(directory=root / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    async def spa(path: str) -> FileResponse:
        if path.split("/", 1)[0] in _RESERVED:
            raise AppError(404, "NOT_FOUND", "요청한 경로를 찾을 수 없습니다.")
        candidate = (root / path).resolve()
        # 경로 탈출(../) 방지: 정적 루트 밖의 파일은 절대 내보내지 않는다
        if path and candidate.is_file() and candidate.is_relative_to(root):
            return FileResponse(candidate)
        # 클라이언트 라우팅 경로(/workspaces/...)는 index.html. 배포 직후 옛 번들을 잡지 않도록 캐시 금지
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
