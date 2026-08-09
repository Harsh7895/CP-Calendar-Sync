from datetime import datetime, timedelta, timezone

from app.models.contest import Contest, ContestType
from app.models.user_settings import UserSettings
from app.services.calendar_sync import _wants_block


def _make_contest(contest_type: ContestType, duration_seconds: int) -> Contest:
    return Contest(
        external_id="1",
        name="Test Contest",
        url=None,
        start_time=datetime.now(timezone.utc) + timedelta(days=1),
        end_time=datetime.now(timezone.utc) + timedelta(days=1, seconds=duration_seconds),
        duration_seconds=duration_seconds,
        contest_type=contest_type,
    )


def test_wants_block_respects_type_filter():
    settings = UserSettings(contest_types_enabled=["rated"], min_duration_minutes=0)
    rated = _make_contest(ContestType.RATED, 3600)
    educational = _make_contest(ContestType.EDUCATIONAL, 3600)
    assert _wants_block(settings, rated) is True
    assert _wants_block(settings, educational) is False


def test_wants_block_respects_min_duration():
    settings = UserSettings(contest_types_enabled=["rated"], min_duration_minutes=60)
    short = _make_contest(ContestType.RATED, 1800)  # 30 minutes
    long = _make_contest(ContestType.RATED, 5400)  # 90 minutes
    assert _wants_block(settings, short) is False
    assert _wants_block(settings, long) is True
