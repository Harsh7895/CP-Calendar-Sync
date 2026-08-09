"""Read/update models for GET|PUT /settings; Update fields are all optional (PATCH-like PUT)."""

from pydantic import BaseModel, ConfigDict, Field


class UserSettingsRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    target_calendar_id: str
    target_calendar_name: str | None
    event_color_id: str | None
    reminder_minutes: list[int]
    contest_types_enabled: list[str]
    auto_sync_enabled: bool
    sync_only_future: bool
    min_duration_minutes: int
    prep_block_minutes: int | None
    review_block_minutes: int | None


class UserSettingsUpdate(BaseModel):
    target_calendar_id: str | None = None
    target_calendar_name: str | None = None
    event_color_id: str | None = None
    reminder_minutes: list[int] | None = None
    contest_types_enabled: list[str] | None = None
    auto_sync_enabled: bool | None = None
    sync_only_future: bool | None = None
    min_duration_minutes: int | None = Field(default=None, ge=0)
    prep_block_minutes: int | None = Field(default=None, ge=0)
    review_block_minutes: int | None = Field(default=None, ge=0)
