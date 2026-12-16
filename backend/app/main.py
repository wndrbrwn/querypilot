from fastapi import FastAPI

from app.api import health
from app.api.v1 import api_router
from app.core.config import get_settings
from app.core.csrf import OriginCheckMiddleware
from app.core.errors import register_error_handlers

settings = get_settings()

app = FastAPI(title="QueryPilot API", version="0.1.0")
app.add_middleware(OriginCheckMiddleware, allowed_origins=settings.allowed_origins)
register_error_handlers(app)
app.include_router(health.router)
app.include_router(api_router)
