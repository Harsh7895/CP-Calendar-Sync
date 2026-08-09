"""Global platform catalog plus per-user platform enable/disable preferences."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.platform import Platform
from app.models.user import User
from app.models.user_platform import UserPlatform
from app.schemas.platform import PlatformRead, UserPlatformRead, UserPlatformsUpdate

router = APIRouter(prefix="/platforms", tags=["platforms"])


@router.get("", response_model=list[PlatformRead])
async def list_platforms(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Platform).order_by(Platform.name))
    return result.scalars().all()


@router.get("/me", response_model=list[UserPlatformRead])
async def my_platforms(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(UserPlatform)
        .where(UserPlatform.user_id == current_user.id)
        .options(selectinload(UserPlatform.platform))
    )
    return result.scalars().all()


@router.put("/me", response_model=list[UserPlatformRead])
async def update_my_platforms(
    payload: UserPlatformsUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    platforms_result = await db.execute(select(Platform).where(Platform.key.in_(payload.platforms.keys())))
    platforms_by_key = {p.key: p for p in platforms_result.scalars().all()}

    existing_result = await db.execute(select(UserPlatform).where(UserPlatform.user_id == current_user.id))
    existing_by_platform_id = {up.platform_id: up for up in existing_result.scalars().all()}

    for key, enabled in payload.platforms.items():
        platform = platforms_by_key.get(key)
        if platform is None:
            continue
        existing = existing_by_platform_id.get(platform.id)
        if existing is None:
            db.add(UserPlatform(user_id=current_user.id, platform_id=platform.id, enabled=enabled))
        else:
            existing.enabled = enabled

    await db.commit()

    result = await db.execute(
        select(UserPlatform)
        .where(UserPlatform.user_id == current_user.id)
        .options(selectinload(UserPlatform.platform))
    )
    return result.scalars().all()
