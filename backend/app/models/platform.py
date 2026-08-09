"""Static catalog of contest sources; is_active gates roadmap platforms (AtCoder/CodeChef) out of the UI."""

from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Platform(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "platforms"

    key: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    contests: Mapped[list["Contest"]] = relationship(back_populates="platform", cascade="all, delete-orphan")
