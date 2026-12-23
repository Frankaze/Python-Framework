"""Unit tests for the framework_utility sign-in policy."""

from datetime import UTC, datetime, timedelta

import pytest

from framework_common.enums.enum_user_lock_reason import EnumUserLockReason
from framework_common.enums.enum_user_status import EnumUserStatus
from framework_utility.auth.sign_in_policy import SignInAccountState, SignInPolicy

# region Constants

MAX_FAILED_COUNT: int = 5
LOCK_MINUTES: int = 15
SESSION_TOKEN_HOURS: int = 24
TEST_NOW: datetime = datetime(2026, 1, 2, 3, 4, 5, 123456, tzinfo=UTC)
LOCK_UNTIL_AT: datetime = TEST_NOW + timedelta(minutes=LOCK_MINUTES)
ADMIN_LOCK_REASONS: tuple[EnumUserLockReason, ...] = (
    EnumUserLockReason.SUSPICIOUS,
    EnumUserLockReason.POLICY_VIOLATION,
    EnumUserLockReason.ADMINISTRATIVE_HOLD,
)

# endregion Constants

# region Internal Methods


def _create_policy() -> SignInPolicy:
    """Return the policy used by every test."""
    return SignInPolicy(MAX_FAILED_COUNT, LOCK_MINUTES, SESSION_TOKEN_HOURS)


def _create_state(
    enm_user_status: EnumUserStatus = EnumUserStatus.ACTIVE,
    int_failed_sign_in_count: int = 0,
) -> SignInAccountState:
    """Return an unlocked account state."""
    return SignInAccountState(
        enm_user_status, None, None, None, int_failed_sign_in_count
    )


def _create_locked_state(
    enm_lock_reason: EnumUserLockReason,
    dt_lock_until_at: datetime | None,
) -> SignInAccountState:
    """Return a locked account state that reached the failure limit."""
    return SignInAccountState(
        EnumUserStatus.LOCKED,
        enm_lock_reason,
        TEST_NOW,
        dt_lock_until_at,
        MAX_FAILED_COUNT,
    )


def _assert_state(
    account_state: SignInAccountState,
    enm_user_status: EnumUserStatus,
    enm_lock_reason: EnumUserLockReason | None,
    dt_lock_at: datetime | None,
    dt_lock_until_at: datetime | None,
    int_failed_sign_in_count: int,
) -> None:
    """Assert every field of an account state."""
    assert account_state.user_status is enm_user_status
    assert account_state.lock_reason is enm_lock_reason
    assert account_state.lock_at == dt_lock_at
    assert account_state.lock_until_at == dt_lock_until_at
    assert account_state.failed_sign_in_count == int_failed_sign_in_count


# endregion Internal Methods

# region Test

# region normalize_user_name


@pytest.mark.unit
def test_normalize_user_name_trims_and_lowercases() -> None:
    """Trim surrounding spaces and lowercase the name."""
    assert SignInPolicy.normalize_user_name("  Alice ") == "alice"


@pytest.mark.unit
def test_normalize_user_name_keeps_inner_space() -> None:
    """Keep spaces inside the name."""
    assert SignInPolicy.normalize_user_name("a b") == "a b"


@pytest.mark.unit
def test_normalize_user_name_applies_nfkc_before_trimming() -> None:
    """Turn full-width letters and spaces into ASCII, then trim and lowercase."""
    assert SignInPolicy.normalize_user_name("　Ａｌｉｃｅ　") == "alice"


# endregion normalize_user_name

# region normalize_password


@pytest.mark.unit
def test_normalize_password_applies_nfkc() -> None:
    """Turn full-width characters into their ASCII forms."""
    assert SignInPolicy.normalize_password("Ａｂｃ１") == "Abc1"


@pytest.mark.unit
def test_normalize_password_keeps_surrounding_spaces() -> None:
    """Keep spaces, because they are part of the password."""
    assert SignInPolicy.normalize_password(" abc ") == " abc "


# endregion normalize_password

# region validate_new_password


@pytest.mark.unit
def test_validate_new_password_rejects_seven_characters() -> None:
    """Reject a password shorter than 8 characters."""
    with pytest.raises(ValueError):
        SignInPolicy.validate_new_password("a" * 7)


@pytest.mark.unit
def test_validate_new_password_accepts_eight_characters() -> None:
    """Accept the minimum length."""
    assert SignInPolicy.validate_new_password("a" * 8) == "a" * 8


@pytest.mark.unit
def test_validate_new_password_accepts_128_characters() -> None:
    """Accept the maximum length."""
    assert SignInPolicy.validate_new_password("a" * 128) == "a" * 128


@pytest.mark.unit
def test_validate_new_password_rejects_129_characters() -> None:
    """Reject a password longer than 128 characters."""
    with pytest.raises(ValueError):
        SignInPolicy.validate_new_password("a" * 129)


@pytest.mark.unit
def test_validate_new_password_returns_normalized_value() -> None:
    """Return the NFKC form that is hashed."""
    assert SignInPolicy.validate_new_password("Ａｂｃｄ１２３４") == "Abcd1234"


@pytest.mark.unit
def test_validate_new_password_counts_length_after_expansion() -> None:
    """Accept 7 input characters that become 8 after NFKC expands the ligature."""
    assert SignInPolicy.validate_new_password("ﬀ" + "a" * 6) == "ff" + "a" * 6


@pytest.mark.unit
def test_validate_new_password_rejects_expansion_beyond_limit() -> None:
    """Reject 65 ligatures that become 130 characters after NFKC."""
    with pytest.raises(ValueError):
        SignInPolicy.validate_new_password("ﬀ" * 65)


# endregion validate_new_password

# region is_locked and can_sign_in


@pytest.mark.unit
@pytest.mark.parametrize("enm_user_status", tuple(EnumUserStatus))
def test_is_locked_only_for_locked_status(enm_user_status: EnumUserStatus) -> None:
    """Report a lock only for the Locked status."""
    assert SignInPolicy.is_locked(_create_state(enm_user_status)) is (
        enm_user_status is EnumUserStatus.LOCKED
    )


@pytest.mark.unit
@pytest.mark.parametrize("enm_user_status", tuple(EnumUserStatus))
def test_can_sign_in_only_for_active_status(enm_user_status: EnumUserStatus) -> None:
    """Allow signing in only for the Active status."""
    assert SignInPolicy.can_sign_in(_create_state(enm_user_status)) is (
        enm_user_status is EnumUserStatus.ACTIVE
    )


# endregion is_locked and can_sign_in

# region record_failed_sign_in


@pytest.mark.unit
def test_record_failed_sign_in_counts_active_account() -> None:
    """Count one failure on an Active account."""
    _account_state: SignInAccountState = _create_state()

    assert _create_policy().record_failed_sign_in(_account_state, TEST_NOW) is True
    _assert_state(_account_state, EnumUserStatus.ACTIVE, None, None, None, 1)


@pytest.mark.unit
def test_record_failed_sign_in_keeps_active_below_limit() -> None:
    """Keep the account Active on the failure before the limit."""
    _account_state: SignInAccountState = _create_state(
        int_failed_sign_in_count=MAX_FAILED_COUNT - 2
    )

    _create_policy().record_failed_sign_in(_account_state, TEST_NOW)

    _assert_state(
        _account_state, EnumUserStatus.ACTIVE, None, None, None, MAX_FAILED_COUNT - 1
    )


@pytest.mark.unit
def test_record_failed_sign_in_locks_at_limit() -> None:
    """Lock the account for the lock period when the count reaches the limit."""
    _account_state: SignInAccountState = _create_state(
        int_failed_sign_in_count=MAX_FAILED_COUNT - 1
    )

    assert _create_policy().record_failed_sign_in(_account_state, TEST_NOW) is True
    _assert_state(
        _account_state,
        EnumUserStatus.LOCKED,
        EnumUserLockReason.TOO_MANY_FAILED_SIGN_INS,
        TEST_NOW,
        LOCK_UNTIL_AT,
        MAX_FAILED_COUNT,
    )


@pytest.mark.unit
def test_record_failed_sign_in_ignores_locked_account() -> None:
    """Neither count nor change a locked account."""
    _account_state: SignInAccountState = _create_locked_state(
        EnumUserLockReason.TOO_MANY_FAILED_SIGN_INS, LOCK_UNTIL_AT
    )

    assert _create_policy().record_failed_sign_in(_account_state, TEST_NOW) is False
    _assert_state(
        _account_state,
        EnumUserStatus.LOCKED,
        EnumUserLockReason.TOO_MANY_FAILED_SIGN_INS,
        TEST_NOW,
        LOCK_UNTIL_AT,
        MAX_FAILED_COUNT,
    )


@pytest.mark.unit
@pytest.mark.parametrize(
    "enm_user_status",
    (EnumUserStatus.PENDING_VERIFICATION, EnumUserStatus.CLOSED),
)
def test_record_failed_sign_in_only_counts_inactive_account(
    enm_user_status: EnumUserStatus,
) -> None:
    """Count past the limit without locking, so a later unlock skips no step."""
    _account_state: SignInAccountState = _create_state(
        enm_user_status, MAX_FAILED_COUNT
    )

    assert _create_policy().record_failed_sign_in(_account_state, TEST_NOW) is True
    _assert_state(
        _account_state, enm_user_status, None, None, None, MAX_FAILED_COUNT + 1
    )


# endregion record_failed_sign_in

# region release_expired_lock


@pytest.mark.unit
def test_release_expired_lock_resets_every_field() -> None:
    """Unlock an expired failed-sign-in lock and clear its fields."""
    _account_state: SignInAccountState = _create_locked_state(
        EnumUserLockReason.TOO_MANY_FAILED_SIGN_INS, LOCK_UNTIL_AT
    )

    assert (
        SignInPolicy.release_expired_lock(
            _account_state, LOCK_UNTIL_AT + timedelta(seconds=1)
        )
        is True
    )
    _assert_state(_account_state, EnumUserStatus.ACTIVE, None, None, None, 0)


@pytest.mark.unit
def test_release_expired_lock_releases_at_lock_until_at() -> None:
    """Unlock at the exact lock_until_at instant."""
    _account_state: SignInAccountState = _create_locked_state(
        EnumUserLockReason.TOO_MANY_FAILED_SIGN_INS, LOCK_UNTIL_AT
    )

    assert SignInPolicy.release_expired_lock(_account_state, LOCK_UNTIL_AT) is True
    assert _account_state.user_status is EnumUserStatus.ACTIVE


@pytest.mark.unit
def test_release_expired_lock_keeps_unexpired_lock() -> None:
    """Keep a lock whose period has not ended."""
    _account_state: SignInAccountState = _create_locked_state(
        EnumUserLockReason.TOO_MANY_FAILED_SIGN_INS, LOCK_UNTIL_AT
    )

    assert (
        SignInPolicy.release_expired_lock(
            _account_state, LOCK_UNTIL_AT - timedelta(microseconds=1)
        )
        is False
    )
    assert _account_state.user_status is EnumUserStatus.LOCKED


@pytest.mark.unit
def test_release_expired_lock_keeps_lock_without_until() -> None:
    """Keep a failed-sign-in lock that has no lock_until_at."""
    _account_state: SignInAccountState = _create_locked_state(
        EnumUserLockReason.TOO_MANY_FAILED_SIGN_INS, None
    )

    assert SignInPolicy.release_expired_lock(_account_state, LOCK_UNTIL_AT) is False
    assert _account_state.user_status is EnumUserStatus.LOCKED


@pytest.mark.unit
@pytest.mark.parametrize("enm_lock_reason", ADMIN_LOCK_REASONS)
def test_release_expired_lock_keeps_admin_lock(
    enm_lock_reason: EnumUserLockReason,
) -> None:
    """Keep locks set by an admin even after lock_until_at."""
    _account_state: SignInAccountState = _create_locked_state(
        enm_lock_reason, LOCK_UNTIL_AT
    )

    assert (
        SignInPolicy.release_expired_lock(
            _account_state, LOCK_UNTIL_AT + timedelta(days=1)
        )
        is False
    )
    assert _account_state.user_status is EnumUserStatus.LOCKED
    assert _account_state.lock_reason is enm_lock_reason


@pytest.mark.unit
def test_release_expired_lock_ignores_unlocked_account() -> None:
    """Leave an unlocked account unchanged."""
    _account_state: SignInAccountState = _create_state(int_failed_sign_in_count=2)

    assert SignInPolicy.release_expired_lock(_account_state, LOCK_UNTIL_AT) is False
    _assert_state(_account_state, EnumUserStatus.ACTIVE, None, None, None, 2)


# endregion release_expired_lock

# region record_successful_sign_in


@pytest.mark.unit
def test_record_successful_sign_in_resets_count() -> None:
    """Reset a positive failure count."""
    _account_state: SignInAccountState = _create_state(int_failed_sign_in_count=3)

    assert SignInPolicy.record_successful_sign_in(_account_state) is True
    assert _account_state.failed_sign_in_count == 0


@pytest.mark.unit
def test_record_successful_sign_in_reports_no_change() -> None:
    """Report no change when the count is already zero."""
    _account_state: SignInAccountState = _create_state()

    assert SignInPolicy.record_successful_sign_in(_account_state) is False
    assert _account_state.failed_sign_in_count == 0


# endregion record_successful_sign_in

# region get_session_expire_at


@pytest.mark.unit
def test_get_session_expire_at_drops_microseconds() -> None:
    """Add the session hours and drop microseconds."""
    _dt_expected: datetime = datetime(2026, 1, 3, 3, 4, 5, tzinfo=UTC)

    _dt_actual: datetime = _create_policy().get_session_expire_at(TEST_NOW)

    assert _dt_actual == _dt_expected
    assert _dt_actual.tzinfo is UTC


@pytest.mark.unit
def test_get_session_expire_at_crosses_month() -> None:
    """Roll over to the next month and keep UTC."""
    _dt_input: datetime = datetime(2026, 1, 31, 23, 59, 59, 999999, tzinfo=UTC)
    _dt_expected: datetime = datetime(2026, 2, 1, 23, 59, 59, tzinfo=UTC)

    _dt_actual: datetime = _create_policy().get_session_expire_at(_dt_input)

    assert _dt_actual == _dt_expected
    assert _dt_actual.tzinfo is UTC


# endregion get_session_expire_at

# endregion Test
