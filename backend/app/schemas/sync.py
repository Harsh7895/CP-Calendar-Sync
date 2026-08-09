"""Models for triggering a sync, polling its Celery task status, and reading sync history."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.sync_log import SyncStatus


class SyncTriggerResponse(BaseModel):
    task_id: str


class SyncTaskStatus(BaseModel):
    task_id: str
    state: str
    result: dict | None = None


class SyncLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    started_at: datetime
    finished_at: datetime | None
    status: SyncStatus
    contests_created: int
    contests_updated: int
    contests_cancelled: int
    error_message: str | None
