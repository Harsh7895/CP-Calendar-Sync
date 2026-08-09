"""Response models for GET /calendar/list and GET /calendar/events."""

import uuid

from pydantic import BaseModel, ConfigDict

from app.models.calendar_event import CalendarEventStatus, CalendarEventType
from app.schemas.contest import ContestRead


class CalendarEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    contest: ContestRead
    google_event_id: str | None
    calendar_id: str
    event_type: CalendarEventType
    status: CalendarEventStatus
    error_message: str | None


class GoogleCalendarListItem(BaseModel):
    id: str
    summary: str
    primary: bool = False
