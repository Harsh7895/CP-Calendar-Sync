"""The contest↔Google-event join; (user_id, contest_id, event_type) is the anti-duplicate key (LLD.md §5.2)."""

import enum
import uuid

from sqlalchemy import Enum, ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class CalendarEventType(str, enum.Enum):
    CONTEST = "contest"
    PREP = "prep"
    REVIEW = "review"


class CalendarEventStatus(str, enum.Enum):
    ACTIVE = "active"
    CANCELLED = "cancelled"
    ERROR = "error"


class CalendarEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "calendar_events"
    __table_args__ = (
        UniqueConstraint("user_id", "contest_id", "event_type", name="uq_user_contest_event_type"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    contest_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("contests.id"), nullable=False)
    google_event_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    calendar_id: Mapped[str] = mapped_column(String(255), nullable=False)
    event_type: Mapped[CalendarEventType] = mapped_column(
        Enum(CalendarEventType, name="calendar_event_type"), default=CalendarEventType.CONTEST, nullable=False
    )
    status: Mapped[CalendarEventStatus] = mapped_column(
        Enum(CalendarEventStatus, name="calendar_event_status"),
        default=CalendarEventStatus.ACTIVE,
        nullable=False,
    )
    error_message: Mapped[str | None] = mapped_column(String(1024), nullable=True)

    user: Mapped["User"] = relationship(back_populates="calendar_events")
    contest: Mapped["Contest"] = relationship(back_populates="calendar_events")
