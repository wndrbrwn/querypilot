import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, StringConstraints

WorkspaceName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class WorkspaceCreate(BaseModel):
    name: WorkspaceName


class WorkspaceUpdate(BaseModel):
    name: WorkspaceName


class WorkspaceResponse(BaseModel):
    id: uuid.UUID
    name: str
    role: str
    created_at: datetime
