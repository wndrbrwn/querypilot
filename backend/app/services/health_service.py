from app.db.session import check_connection, get_analytics_engine, get_app_engine
from app.schemas.health import DbHealthResponse


def check_databases() -> DbHealthResponse:
    app_ok = check_connection(get_app_engine())
    analytics_ok = check_connection(get_analytics_engine())
    return DbHealthResponse(
        status="ok" if app_ok and analytics_ok else "degraded",
        app_db=app_ok,
        analytics_db=analytics_ok,
    )
