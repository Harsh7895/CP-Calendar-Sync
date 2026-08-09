"""Aggregates every v1 sub-router; mounted once in app.main under /api/v1."""

from fastapi import APIRouter

from app.api.v1 import auth, calendar, contests, platforms, settings, sync

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(platforms.router)
api_router.include_router(contests.router)
api_router.include_router(settings.router)
api_router.include_router(calendar.router)
api_router.include_router(sync.router)
