"""Contest read model plus the request/response pair for the live preview endpoint."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.contest import ContestStatus, ContestType


class ContestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    platform_id: uuid.UUID
    external_id: str
    name: str
    url: str | None
    start_time: datetime
    end_time: datetime
    duration_seconds: int
    status: ContestStatus
    contest_type: ContestType


class ContestPreviewRequest(BaseModel):
    platform_keys: list[str]


class ContestPreviewResponse(BaseModel):
    contests: list[ContestRead]
