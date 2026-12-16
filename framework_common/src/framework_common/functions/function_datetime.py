"""Shared datetime helpers."""

from datetime import UTC, datetime
from typing import overload


@overload
def to_utc_aware(dt_value: datetime) -> datetime: ...


@overload
def to_utc_aware(dt_value: None) -> None: ...


def to_utc_aware(dt_value: datetime | None) -> datetime | None:
    """Return a UTC-aware value for a naive UTC or an aware datetime.

    A naive value is treated as UTC and gets ``tzinfo=UTC``. Use it only for
    values already known to be UTC, such as TIMESTAMP columns stored as naive
    UTC, never for a local naive time of unknown zone. An aware value is
    converted with ``astimezone(UTC)``, so the instant is kept and the offset
    becomes +00:00. ``None`` returns ``None``.
    """
    if dt_value is None:
        return None
    if dt_value.utcoffset() is None:
        return dt_value.replace(tzinfo=UTC)
    return dt_value.astimezone(UTC)


@overload
def to_utc_naive(dt_value: datetime) -> datetime: ...


@overload
def to_utc_naive(dt_value: None) -> None: ...


def to_utc_naive(dt_value: datetime | None) -> datetime | None:
    """Convert an aware value to naive UTC for storage in a TIMESTAMP column.

    A naive value is rejected: its time zone is unknown, so it cannot be stored
    under the UTC contract.
    """
    if dt_value is None:
        return None
    if dt_value.utcoffset() is None:
        raise ValueError("A timezone-aware datetime is required.")
    return dt_value.astimezone(UTC).replace(tzinfo=None)
