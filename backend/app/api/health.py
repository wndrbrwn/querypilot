from fastapi import APIRouter, Response

from app.schemas.health import DbHealthResponse, HealthResponse
from app.services.health_service import check_databases

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """서버가 살아 있는지만 확인합니다."""
    return HealthResponse(status="ok")


@router.get("/health/db", response_model=DbHealthResponse)
def health_db(response: Response) -> DbHealthResponse:
    """앱 DB와 분석 DB 연결을 확인합니다. 하나라도 실패하면 503."""
    result = check_databases()
    if result.status != "ok":
        response.status_code = 503
    return result
