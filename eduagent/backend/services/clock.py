"""The learner's own calendar day.

The browser sends its IANA zone in X-Timezone. Middleware stores it per request, so
"today" and streaks follow the learner instead of the server.
"""

from contextvars import ContextVar
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from config import get_settings

_zone: ContextVar[ZoneInfo | None] = ContextVar("zone", default=None)


def set_zone(name: str | None) -> None:
    try:
        _zone.set(ZoneInfo(name) if name and len(name) < 64 else None)
    except (KeyError, ValueError, OSError):
        _zone.set(None)


def zone() -> ZoneInfo:
    return _zone.get() or ZoneInfo(get_settings().default_timezone)


def today() -> date:
    return datetime.now(zone()).date()


def local_date(value: datetime) -> date:
    if value.tzinfo is None:  # SQLite drops the offset; stored values are UTC
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(zone()).date()


def day_start(value: date) -> datetime:
    return datetime(value.year, value.month, value.day, tzinfo=zone()).astimezone(timezone.utc)
