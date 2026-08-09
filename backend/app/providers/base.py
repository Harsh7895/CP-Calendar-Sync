from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class NormalizedContest:
    """Platform-agnostic contest representation produced by every provider."""

    external_id: str
    name: str
    url: str | None
    start_time: datetime  # timezone-aware, UTC
    duration_seconds: int
    contest_type: str  # "rated" | "unrated" | "educational" | "unknown"
    raw: dict = field(default_factory=dict)


class ContestProvider(ABC):
    """Base class every contest data source must implement.

    Keeping platform-specific scraping/API quirks behind this interface means
    the sync engine, database schema, and Google Calendar logic never need to
    know which platform a contest came from.
    """

    platform_key: str
    platform_name: str

    @abstractmethod
    def fetch_upcoming(self) -> list[NormalizedContest]:
        """Return all known upcoming (not yet finished) contests."""
        raise NotImplementedError
