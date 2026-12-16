from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ok"]


class DbHealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    app_db: bool
    analytics_db: bool
