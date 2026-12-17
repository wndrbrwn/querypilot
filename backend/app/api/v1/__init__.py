from fastapi import APIRouter

from app.api.v1 import analyses, auth, dashboards, data, query, reports, workspaces

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(workspaces.router)
api_router.include_router(data.router)
api_router.include_router(query.router)
api_router.include_router(analyses.router)
api_router.include_router(dashboards.router)
api_router.include_router(reports.router)
