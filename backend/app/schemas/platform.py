"""Platform catalog + per-user enable/disable read/update models."""

import uuid

from pydantic import BaseModel, ConfigDict


class PlatformRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    key: str
    name: str
    is_active: bool


class UserPlatformRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    platform: PlatformRead
    enabled: bool


class UserPlatformsUpdate(BaseModel):
    platforms: dict[str, bool]
