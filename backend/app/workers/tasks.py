import asyncio
import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.models.platform import Platform
from app.models.sync_log import SyncLog, SyncStatus
from app.models.user import User
from app.services.calendar_sync import sync_user_calendar
from app.services.contest_ingestion import ingest_platform_contests
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)
settings = get_settings()


def _run(coro_factory):
    """Celery's default worker pool is synchronous, so each task execution
    gets a brand-new asyncio event loop via asyncio.run(). asyncpg
    connections are bound to the loop that created them, so the FastAPI
    app's long-lived engine (app.db.session) can't safely be reused here -
    a connection pooled during one task's loop would be dead by the next
    task's loop, causing intermittent 'NoneType has no attribute send'
    crashes. Instead, build a fresh engine per task run and dispose it
    before the loop closes.
    """

    async def runner():
        engine = create_async_engine(settings.database_url, pool_pre_ping=True)
        session_factory = async_sessionmaker(bind=engine, expire_on_commit=False, class_=AsyncSession)
        try:
            return await coro_factory(session_factory)
        finally:
            await engine.dispose()

    return asyncio.run(runner())


async def _fetch_contests_all_platforms(session_factory) -> dict:
    summary: dict[str, dict] = {}
    async with session_factory() as db:
        result = await db.execute(select(Platform).where(Platform.is_active.is_(True)))
        platforms = result.scalars().all()

        for platform in platforms:
            log = SyncLog(
                platform_id=platform.id,
                started_at=datetime.now(timezone.utc),
                status=SyncStatus.RUNNING,
            )
            db.add(log)
            await db.flush()
            try:
                ingestion_result = await ingest_platform_contests(db, platform)
                log.status = SyncStatus.SUCCESS
                log.contests_created = ingestion_result.created
                log.contests_updated = ingestion_result.updated
                log.contests_cancelled = ingestion_result.cancelled
                summary[platform.key] = {
                    "created": ingestion_result.created,
                    "updated": ingestion_result.updated,
                    "cancelled": ingestion_result.cancelled,
                }
            except Exception as exc:  # noqa: BLE001 - one platform failing shouldn't break others
                logger.exception("Contest ingestion failed for platform %s", platform.key)
                log.status = SyncStatus.FAILED
                log.error_message = str(exc)[:2000]
                summary[platform.key] = {"error": str(exc)[:500]}
            finally:
                log.finished_at = datetime.now(timezone.utc)

        await db.commit()
    return summary


async def _sync_all_user_calendars(session_factory) -> dict:
    summary = {"users_synced": 0, "errors": 0}
    async with session_factory() as db:
        result = await db.execute(select(User).where(User.is_active.is_(True)))
        users = result.scalars().all()

        for user in users:
            log = SyncLog(user_id=user.id, started_at=datetime.now(timezone.utc), status=SyncStatus.RUNNING)
            db.add(log)
            await db.flush()
            try:
                sync_result = await sync_user_calendar(db, user)
                log.status = SyncStatus.SUCCESS if sync_result.errors == 0 else SyncStatus.PARTIAL
                log.contests_created = sync_result.created
                log.contests_updated = sync_result.updated
                log.contests_cancelled = sync_result.deleted
                summary["users_synced"] += 1
            except Exception as exc:  # noqa: BLE001
                logger.exception("Calendar sync failed for user %s", user.id)
                log.status = SyncStatus.FAILED
                log.error_message = str(exc)[:2000]
                summary["errors"] += 1
            finally:
                log.finished_at = datetime.now(timezone.utc)

        await db.commit()
    return summary


async def _sync_user_now(session_factory, user_id: str) -> dict:
    async with session_factory() as db:
        result = await db.execute(select(User).where(User.id == uuid.UUID(user_id)))
        user = result.scalar_one_or_none()
        if user is None:
            return {"error": "user not found"}

        log = SyncLog(user_id=user.id, started_at=datetime.now(timezone.utc), status=SyncStatus.RUNNING)
        db.add(log)
        await db.flush()
        try:
            sync_result = await sync_user_calendar(db, user)
            log.status = SyncStatus.SUCCESS if sync_result.errors == 0 else SyncStatus.PARTIAL
            log.contests_created = sync_result.created
            log.contests_updated = sync_result.updated
            log.contests_cancelled = sync_result.deleted
            await db.commit()
            return {
                "created": sync_result.created,
                "updated": sync_result.updated,
                "deleted": sync_result.deleted,
                "errors": sync_result.errors,
            }
        except Exception as exc:  # noqa: BLE001
            logger.exception("Manual sync failed for user %s", user_id)
            log.status = SyncStatus.FAILED
            log.error_message = str(exc)[:2000]
            await db.commit()
            raise
        finally:
            log.finished_at = datetime.now(timezone.utc)


@celery_app.task(name="app.workers.tasks.fetch_contests_all_platforms_task")
def fetch_contests_all_platforms_task() -> dict:
    return _run(_fetch_contests_all_platforms)


@celery_app.task(name="app.workers.tasks.sync_all_user_calendars_task")
def sync_all_user_calendars_task() -> dict:
    return _run(_sync_all_user_calendars)


@celery_app.task(name="app.workers.tasks.sync_user_now_task", bind=True, max_retries=2)
def sync_user_now_task(self, user_id: str) -> dict:
    try:
        return _run(lambda session_factory: _sync_user_now(session_factory, user_id))
    except Exception as exc:
        raise self.retry(exc=exc, countdown=10)
