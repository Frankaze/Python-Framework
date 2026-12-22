"""Unit tests for the framework_common datetime helpers."""

from datetime import UTC, datetime, timedelta, timezone

import pytest

from framework_common.functions.function_datetime import to_utc_aware, to_utc_naive

# region Constants

TIMEZONE_UTC_MINUS_5: timezone = timezone(timedelta(hours=-5))
TIMEZONE_UTC_PLUS_8: timezone = timezone(timedelta(hours=8))

# endregion Constants

# region Test

# region to_utc_aware


@pytest.mark.unit
def test_to_utc_aware_returns_none_for_none() -> None:
    """Return None unchanged."""
    assert to_utc_aware(None) is None


@pytest.mark.unit
def test_to_utc_aware_attaches_utc_to_naive_value() -> None:
    """Treat a naive value as UTC and keep its clock fields."""
    _dt_input: datetime = datetime(2026, 1, 2, 3, 4, 5, 123456)
    _dt_expected: datetime = datetime(2026, 1, 2, 3, 4, 5, 123456, tzinfo=UTC)

    _dt_actual: datetime = to_utc_aware(_dt_input)

    assert _dt_actual == _dt_expected
    assert _dt_actual.tzinfo is UTC


@pytest.mark.unit
def test_to_utc_aware_keeps_utc_aware_value() -> None:
    """Keep the same UTC instant for a UTC-aware value."""
    _dt_input: datetime = datetime(2026, 1, 2, 3, 4, 5, 123456, tzinfo=UTC)
    _dt_expected: datetime = datetime(2026, 1, 2, 3, 4, 5, 123456, tzinfo=UTC)

    _dt_actual: datetime = to_utc_aware(_dt_input)

    assert _dt_actual == _dt_expected
    assert _dt_actual.tzinfo is UTC


@pytest.mark.unit
def test_to_utc_aware_converts_offset_value_across_date() -> None:
    """Convert a +08:00 value to UTC on the previous date."""
    _dt_input: datetime = datetime(
        2026, 1, 2, 3, 4, 5, 123456, tzinfo=TIMEZONE_UTC_PLUS_8
    )
    _dt_expected: datetime = datetime(2026, 1, 1, 19, 4, 5, 123456, tzinfo=UTC)

    _dt_actual: datetime = to_utc_aware(_dt_input)

    assert _dt_actual == _dt_expected
    assert _dt_actual.tzinfo is UTC


@pytest.mark.unit
def test_to_utc_aware_converts_negative_offset_across_year() -> None:
    """Convert a -05:00 value to UTC on the next date and year."""
    _dt_input: datetime = datetime(2026, 12, 31, 22, 15, tzinfo=TIMEZONE_UTC_MINUS_5)
    _dt_expected: datetime = datetime(2027, 1, 1, 3, 15, tzinfo=UTC)

    _dt_actual: datetime = to_utc_aware(_dt_input)

    assert _dt_actual == _dt_expected
    assert _dt_actual.tzinfo is UTC
    assert _dt_actual.isoformat() == "2027-01-01T03:15:00+00:00"


# endregion to_utc_aware

# region to_utc_naive


@pytest.mark.unit
def test_to_utc_naive_returns_none_for_none() -> None:
    """Return None unchanged."""
    assert to_utc_naive(None) is None


@pytest.mark.unit
def test_to_utc_naive_removes_utc_timezone() -> None:
    """Remove the UTC timezone and keep the clock fields."""
    _dt_input: datetime = datetime(2026, 1, 2, 3, 4, 5, 123456, tzinfo=UTC)
    _dt_expected: datetime = datetime(2026, 1, 2, 3, 4, 5, 123456)

    _dt_actual: datetime = to_utc_naive(_dt_input)

    assert _dt_actual == _dt_expected
    assert _dt_actual.tzinfo is None


@pytest.mark.unit
def test_to_utc_naive_converts_offset_value_before_removing_timezone() -> None:
    """Convert a +08:00 value to UTC on the previous date, then drop tzinfo."""
    _dt_input: datetime = datetime(
        2026, 1, 2, 3, 4, 5, 123456, tzinfo=TIMEZONE_UTC_PLUS_8
    )
    _dt_expected: datetime = datetime(2026, 1, 1, 19, 4, 5, 123456)

    _dt_actual: datetime = to_utc_naive(_dt_input)

    assert _dt_actual == _dt_expected
    assert _dt_actual.tzinfo is None


@pytest.mark.unit
def test_to_utc_naive_rejects_naive_value() -> None:
    """Reject a naive value because its timezone is unknown."""
    _dt_input: datetime = datetime(2026, 1, 2, 3, 4, 5, 123456)

    with pytest.raises(ValueError, match="timezone-aware datetime is required"):
        to_utc_naive(_dt_input)


# endregion to_utc_naive

# endregion Test
