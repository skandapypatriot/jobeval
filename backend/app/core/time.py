"""UTC time helpers. Every persisted timestamp is a timezone-aware UTC value."""

from __future__ import annotations

from datetime import UTC, datetime


def utcnow() -> datetime:
    """Current time as an aware UTC datetime."""

    return datetime.now(UTC)


def iso(value: datetime | None) -> str | None:
    """Format a datetime as an ISO-8601 UTC string (``...Z``)."""

    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")
