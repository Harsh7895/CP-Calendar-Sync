"""Google Calendar listing and the user-facing view/unsync of synced events."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.calendar_event import CalendarEvent, CalendarEventStatus
from app.models.user import User
from app.schemas.calendar_event import CalendarEventRead, GoogleCalendarListItem
from app.services.google_calendar import GoogleCalendarClient

router = APIRouter(prefix="/calendar", tags=["calendar"])


@router.get("/list", response_model=list[GoogleCalendarListItem])
async def list_google_calendars(current_user: User = Depends(get_current_user)):
    if not current_user.google_refresh_token_encrypted:
        raise HTTPException(status_code=400, detail="Google account not connected")
    client = GoogleCalendarClient(current_user)
    return client.list_calendars()


@router.get("/events", response_model=list[CalendarEventRead])
async def list_calendar_events(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(CalendarEvent)
        .where(CalendarEvent.user_id == current_user.id)
        .options(selectinload(CalendarEvent.contest))
        .order_by(CalendarEvent.created_at.desc())
    )
    return result.scalars().all()


@router.delete("/events/{event_id}")
async def delete_calendar_event(
    event_id: str, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(CalendarEvent).where(CalendarEvent.id == event_id, CalendarEvent.user_id == current_user.id)
    )
    event = result.scalar_one_or_none()
    if event is None:
        raise HTTPException(status_code=404, detail="Calendar event not found")

    if event.status == CalendarEventStatus.ACTIVE and event.google_event_id:
        client = GoogleCalendarClient(current_user)
        client.delete_event(event.calendar_id, event.google_event_id)

    event.status = CalendarEventStatus.CANCELLED
    await db.commit()
    return {"detail": "unsynced"}
