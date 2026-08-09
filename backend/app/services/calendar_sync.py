import logging
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.calendar_event import CalendarEvent, CalendarEventStatus, CalendarEventType
from app.models.contest import Contest, ContestStatus
from app.models.platform import Platform
from app.models.user import User
from app.models.user_platform import UserPlatform
from app.models.user_settings import UserSettings
from app.services.google_calendar import GoogleCalendarClient, build_event_description

logger = logging.getLogger(__name__)


class CalendarSyncResult:
    def __init__(self) -> None:
        self.created = 0
        self.updated = 0
        self.deleted = 0
        self.errors = 0


def _wants_block(settings: UserSettings, contest: Contest) -> bool:
    if contest.contest_type.value not in settings.contest_types_enabled:
        return False
    if contest.duration_seconds < settings.min_duration_minutes * 60:
        return False
    return True


async def sync_user_calendar(db: AsyncSession, user: User) -> CalendarSyncResult:
    result = CalendarSyncResult()

    settings_row = await db.execute(select(UserSettings).where(UserSettings.user_id == user.id))
    settings = settings_row.scalar_one_or_none()
    if settings is None or not user.google_refresh_token_encrypted:
        return result

    enabled_platform_rows = await db.execute(
        select(UserPlatform.platform_id).where(UserPlatform.user_id == user.id, UserPlatform.enabled.is_(True))
    )
    enabled_platform_ids = {row[0] for row in enabled_platform_rows.all()}
    if not enabled_platform_ids:
        return result

    contests_rows = await db.execute(
        select(Contest).where(Contest.platform_id.in_(enabled_platform_ids)).options(selectinload(Contest.platform))
    )
    contests_by_id = {c.id: c for c in contests_rows.scalars().all()}
    if not contests_by_id:
        return result

    existing_events_rows = await db.execute(
        select(CalendarEvent).where(
            CalendarEvent.user_id == user.id, CalendarEvent.contest_id.in_(contests_by_id.keys())
        )
    )
    existing_events = existing_events_rows.scalars().all()
    events_by_key: dict[tuple, CalendarEvent] = {(e.contest_id, e.event_type): e for e in existing_events}

    client = GoogleCalendarClient(user)
    calendar_id = settings.target_calendar_id

    for contest in contests_by_id.values():
        wants = _wants_block(settings, contest) if contest.status == ContestStatus.UPCOMING else False

        blocks = [(CalendarEventType.CONTEST, contest.start_time, contest.end_time, contest.name)]
        if wants and settings.prep_block_minutes:
            prep_start = contest.start_time - timedelta(minutes=settings.prep_block_minutes)
            blocks.append((CalendarEventType.PREP, prep_start, contest.start_time, f"Prep: {contest.name}"))
        if wants and settings.review_block_minutes:
            review_end = contest.end_time + timedelta(minutes=settings.review_block_minutes)
            blocks.append((CalendarEventType.REVIEW, contest.end_time, review_end, f"Review: {contest.name}"))

        wanted_types = {b[0] for b in blocks} if wants else set()

        for event_type, start, end, title in blocks:
            key = (contest.id, event_type)
            existing = events_by_key.get(key)

            if not wants:
                continue

            description = build_event_description(contest.url, contest.platform.name)
            try:
                if existing is None or existing.status != CalendarEventStatus.ACTIVE:
                    google_event_id = client.create_event(
                        calendar_id, title, description, start, end, settings.reminder_minutes, settings.event_color_id
                    )
                    if existing is None:
                        db.add(
                            CalendarEvent(
                                user_id=user.id,
                                contest_id=contest.id,
                                google_event_id=google_event_id,
                                calendar_id=calendar_id,
                                event_type=event_type,
                                status=CalendarEventStatus.ACTIVE,
                            )
                        )
                    else:
                        existing.google_event_id = google_event_id
                        existing.status = CalendarEventStatus.ACTIVE
                        existing.error_message = None
                    result.created += 1
                else:
                    client.update_event(
                        calendar_id, existing.google_event_id, title, description, start, end,
                        settings.reminder_minutes, settings.event_color_id,
                    )
                    result.updated += 1
            except Exception as exc:  # noqa: BLE001 - persist error, continue other contests
                logger.exception("Failed to sync calendar event for contest %s", contest.id)
                if existing is not None:
                    existing.status = CalendarEventStatus.ERROR
                    existing.error_message = str(exc)[:1000]
                result.errors += 1

        # Remove blocks that are no longer wanted (e.g. contest cancelled, or filtered out by settings)
        for event_type in (CalendarEventType.CONTEST, CalendarEventType.PREP, CalendarEventType.REVIEW):
            key = (contest.id, event_type)
            existing = events_by_key.get(key)
            if existing is None or existing.status != CalendarEventStatus.ACTIVE:
                continue
            if not wants or (event_type != CalendarEventType.CONTEST and event_type not in wanted_types):
                try:
                    client.delete_event(existing.calendar_id, existing.google_event_id)
                    existing.status = CalendarEventStatus.CANCELLED
                    result.deleted += 1
                except Exception:
                    logger.exception("Failed to delete calendar event %s", existing.id)
                    result.errors += 1

    await db.flush()
    return result
