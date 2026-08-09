"""Contest listing (DB-backed) and live provider preview (no DB write)."""

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.contest import Contest, ContestStatus
from app.models.platform import Platform
from app.models.user import User
from app.providers import PROVIDER_REGISTRY
from app.schemas.contest import ContestPreviewRequest, ContestPreviewResponse, ContestRead

router = APIRouter(prefix="/contests", tags=["contests"])


@router.get("", response_model=list[ContestRead])
async def list_contests(
    platform: str | None = Query(default=None),
    upcoming_only: bool = Query(default=True),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(Contest)
    if platform:
        platform_row = await db.execute(select(Platform).where(Platform.key == platform))
        platform_obj = platform_row.scalar_one_or_none()
        if platform_obj is None:
            return []
        stmt = stmt.where(Contest.platform_id == platform_obj.id)
    if upcoming_only:
        stmt = stmt.where(Contest.status == ContestStatus.UPCOMING, Contest.start_time > datetime.now(timezone.utc))
    stmt = stmt.order_by(Contest.start_time)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/preview", response_model=ContestPreviewResponse)
async def preview_contests(payload: ContestPreviewRequest, current_user: User = Depends(get_current_user)):
    """Fetch contests live from providers without touching the DB or
    Google Calendar - used by the onboarding UI to show what *would* be
    synced before the user clicks 'Sync Contests'."""
    contests: list[ContestRead] = []
    for key in payload.platform_keys:
        provider_cls = PROVIDER_REGISTRY.get(key)
        if provider_cls is None:
            continue
        provider = provider_cls()
        try:
            fetched = provider.fetch_upcoming()
        except Exception:
            continue
        for c in fetched:
            contests.append(
                ContestRead(
                    id=uuid.uuid4(),
                    platform_id=uuid.uuid4(),
                    external_id=c.external_id,
                    name=c.name,
                    url=c.url,
                    start_time=c.start_time,
                    end_time=c.start_time + timedelta(seconds=c.duration_seconds),
                    duration_seconds=c.duration_seconds,
                    status=ContestStatus.UPCOMING,
                    contest_type=c.contest_type,
                )
            )
    contests.sort(key=lambda c: c.start_time)
    return ContestPreviewResponse(contests=contests)
