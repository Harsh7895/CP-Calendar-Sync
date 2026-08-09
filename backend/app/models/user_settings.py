"""One-to-one sync preferences per user (target calendar, filters, reminders, prep/review blocks)."""

import uuid

from sqlalchemy import Boolean, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class UserSettings(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "user_settings"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), unique=True, nullable=False
    )

    target_calendar_id: Mapped[str] = mapped_column(String(255), default="primary", nullable=False)
    target_calendar_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    event_color_id: Mapped[str | None] = mapped_column(String(8), nullable=True)

    # Reminder minutes-before list, e.g. [30, 60]
    reminder_minutes: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)

    # Contest type filters, e.g. ["rated", "unrated"]
    contest_types_enabled: Mapped[list] = mapped_column(
        JSONB, default=lambda: ["rated", "unrated", "educational", "unknown"], nullable=False
    )

    auto_sync_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sync_only_future: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    min_duration_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    prep_block_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    review_block_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)

    user: Mapped["User"] = relationship(back_populates="settings")
