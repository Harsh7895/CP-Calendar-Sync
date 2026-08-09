import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.contest import Contest, ContestStatus
from app.models.platform import Platform
from app.providers import PROVIDER_REGISTRY
from app.providers.base import NormalizedContest

logger = logging.getLogger(__name__)


class ContestIngestionResult:
    def __init__(self) -> None:
        self.created = 0
        self.updated = 0
        self.cancelled = 0


async def ingest_platform_contests(db: AsyncSession, platform: Platform) -> ContestIngestionResult:
    """Fetch upcoming contests from a platform's provider and upsert them.

    A contest present in the DB but no longer returned by the provider (and
    still in the future) is marked CANCELLED rather than deleted, so that a
    downstream calendar sync can remove the corresponding Google event.
    """
    result = ContestIngestionResult()
    provider_cls = PROVIDER_REGISTRY.get(platform.key)
    if provider_cls is None:
        logger.warning("No provider registered for platform key=%s", platform.key)
        return result

    provider = provider_cls()
    try:
        fetched: list[NormalizedContest] = provider.fetch_upcoming()
    except Exception:
        logger.exception("Provider %s failed to fetch upcoming contests", platform.key)
        raise

    fetched_ids = {c.external_id for c in fetched}
    now = datetime.now(timezone.utc)

    existing_rows = await db.execute(
        select(Contest).where(Contest.platform_id == platform.id, Contest.start_time > now)
    )
    existing_by_external_id = {c.external_id: c for c in existing_rows.scalars().all()}

    for normalized in fetched:
        end_time = normalized.start_time + timedelta(seconds=normalized.duration_seconds)
        existing = existing_by_external_id.get(normalized.external_id)

        if existing is None:
            db.add(
                Contest(
                    platform_id=platform.id,
                    external_id=normalized.external_id,
                    name=normalized.name,
                    url=normalized.url,
                    start_time=normalized.start_time,
                    end_time=end_time,
                    duration_seconds=normalized.duration_seconds,
                    status=ContestStatus.UPCOMING,
                    contest_type=normalized.contest_type,
                    raw_data=normalized.raw,
                    last_synced_at=now,
                )
            )
            result.created += 1
        else:
            changed = (
                existing.name != normalized.name
                or existing.start_time != normalized.start_time
                or existing.duration_seconds != normalized.duration_seconds
                or existing.status != ContestStatus.UPCOMING
            )
            if changed:
                existing.name = normalized.name
                existing.url = normalized.url
                existing.start_time = normalized.start_time
                existing.end_time = end_time
                existing.duration_seconds = normalized.duration_seconds
                existing.status = ContestStatus.UPCOMING
                existing.contest_type = normalized.contest_type
                existing.raw_data = normalized.raw
                result.updated += 1
            existing.last_synced_at = now

    for external_id, existing in existing_by_external_id.items():
        if external_id not in fetched_ids and existing.status != ContestStatus.CANCELLED:
            existing.status = ContestStatus.CANCELLED
            existing.last_synced_at = now
            result.cancelled += 1

    await db.flush()
    return result
