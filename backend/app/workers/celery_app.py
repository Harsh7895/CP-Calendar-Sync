"""Celery app + beat schedule; imported by both the worker/beat CLI entrypoints and the API (to enqueue tasks)."""

from celery import Celery
from celery.schedules import schedule

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "cpcal",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
)

celery_app.conf.beat_schedule = {
    "fetch-contests-all-platforms": {
        "task": "app.workers.tasks.fetch_contests_all_platforms_task",
        "schedule": schedule(settings.contest_fetch_interval_seconds),
    },
    "sync-all-user-calendars": {
        "task": "app.workers.tasks.sync_all_user_calendars_task",
        "schedule": schedule(settings.calendar_sync_interval_seconds),
    },
}
