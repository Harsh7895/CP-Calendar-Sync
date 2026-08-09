"""Manual sync trigger, Celery task status polling, and sync history."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.sync_log import SyncLog
from app.models.user import User
from app.schemas.sync import SyncLogRead, SyncTaskStatus, SyncTriggerResponse
from app.workers.celery_app import celery_app
from app.workers.tasks import sync_user_now_task

router = APIRouter(prefix="/sync", tags=["sync"])


@router.post("/run", response_model=SyncTriggerResponse)
async def trigger_sync(current_user: User = Depends(get_current_user)):
    task = sync_user_now_task.delay(str(current_user.id))
    return SyncTriggerResponse(task_id=task.id)


@router.get("/status/{task_id}", response_model=SyncTaskStatus)
async def sync_status(task_id: str):
    async_result = celery_app.AsyncResult(task_id)
    return SyncTaskStatus(
        task_id=task_id,
        state=async_result.state,
        result=async_result.result if async_result.successful() else None,
    )


@router.get("/logs", response_model=list[SyncLogRead])
async def sync_logs(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(SyncLog)
        .where(SyncLog.user_id == current_user.id)
        .order_by(SyncLog.started_at.desc())
        .limit(20)
    )
    return result.scalars().all()
