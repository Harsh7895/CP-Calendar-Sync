"""Ingested contest catalog; (platform_id, external_id) is the anti-duplicate key (LLD.md §5.1)."""

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ContestStatus(str, enum.Enum):
    UPCOMING = "upcoming"
    RUNNING = "running"
    FINISHED = "finished"
    CANCELLED = "cancelled"


class ContestType(str, enum.Enum):
    RATED = "rated"
    UNRATED = "unrated"
    EDUCATIONAL = "educational"
    UNKNOWN = "unknown"


class Contest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "contests"
    __table_args__ = (UniqueConstraint("platform_id", "external_id", name="uq_contest_platform_external_id"),)

    platform_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("platforms.id"), nullable=False)
    external_id: Mapped[str] = mapped_column(String(128), nullable=False)
    name: Mapped[str] = mapped_column(String(512), nullable=False)
    url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    duration_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[ContestStatus] = mapped_column(
        Enum(ContestStatus, name="contest_status"), default=ContestStatus.UPCOMING, nullable=False
    )
    contest_type: Mapped[ContestType] = mapped_column(
        Enum(ContestType, name="contest_type"), default=ContestType.UNKNOWN, nullable=False
    )
    raw_data: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    platform: Mapped["Platform"] = relationship(back_populates="contests")
    calendar_events: Mapped[list["CalendarEvent"]] = relationship(back_populates="contest")
