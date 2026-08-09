"""Which platforms a user has opted into syncing (the checkboxes on /dashboard)."""

import uuid

from sqlalchemy import Boolean, ForeignKey, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class UserPlatform(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "user_platforms"
    __table_args__ = (UniqueConstraint("user_id", "platform_id", name="uq_user_platform"),)

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    platform_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("platforms.id"), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    user: Mapped["User"] = relationship(back_populates="platforms")
    platform: Mapped["Platform"] = relationship()
