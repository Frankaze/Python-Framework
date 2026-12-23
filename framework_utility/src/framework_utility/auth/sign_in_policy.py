"""Sign-in, lock and session rules for user accounts without I/O."""

import unicodedata
from datetime import datetime, timedelta

from framework_common.enums.enum_user_lock_reason import EnumUserLockReason
from framework_common.enums.enum_user_status import EnumUserStatus


class SignInAccountState:
    """Carry the account fields that sign-in rules read and change.

    Times are timezone-aware UTC. The service copies the fields from the
    entity, lets SignInPolicy change them, and writes them back.
    """

    # region Properties

    @property
    def user_status(self) -> EnumUserStatus:
        return self._enm_user_status

    @user_status.setter
    def user_status(self, enm_user_status: EnumUserStatus) -> None:
        self._enm_user_status = enm_user_status

    @property
    def lock_reason(self) -> EnumUserLockReason | None:
        return self._enm_lock_reason

    @lock_reason.setter
    def lock_reason(self, enm_lock_reason: EnumUserLockReason | None) -> None:
        self._enm_lock_reason = enm_lock_reason

    @property
    def lock_at(self) -> datetime | None:
        return self._dt_lock_at

    @lock_at.setter
    def lock_at(self, dt_lock_at: datetime | None) -> None:
        self._dt_lock_at = dt_lock_at

    @property
    def lock_until_at(self) -> datetime | None:
        return self._dt_lock_until_at

    @lock_until_at.setter
    def lock_until_at(self, dt_lock_until_at: datetime | None) -> None:
        self._dt_lock_until_at = dt_lock_until_at

    @property
    def failed_sign_in_count(self) -> int:
        return self._int_failed_sign_in_count

    @failed_sign_in_count.setter
    def failed_sign_in_count(self, int_failed_sign_in_count: int) -> None:
        self._int_failed_sign_in_count = int_failed_sign_in_count

    # endregion Properties

    # region Constructor & Special Methods

    def __init__(
        self,
        enm_user_status: EnumUserStatus,
        enm_lock_reason: EnumUserLockReason | None,
        dt_lock_at: datetime | None,
        dt_lock_until_at: datetime | None,
        int_failed_sign_in_count: int,
    ) -> None:
        self._enm_user_status: EnumUserStatus = enm_user_status

        self._enm_lock_reason: EnumUserLockReason | None = enm_lock_reason
        self._dt_lock_at: datetime | None = dt_lock_at
        self._dt_lock_until_at: datetime | None = dt_lock_until_at

        self._int_failed_sign_in_count: int = int_failed_sign_in_count

    # endregion Constructor & Special Methods


class SignInPolicy:
    """Apply the configured sign-in policy to plain values.

    The composition root passes the policy values from Settings; this class
    keeps no defaults of its own. Every time is timezone-aware UTC.
    """

    # region Constructor & Special Methods

    def __init__(
        self,
        int_max_failed_count: int,
        int_lock_minutes: int,
        int_session_token_hours: int,
    ) -> None:
        self._int_max_failed_count: int = int_max_failed_count
        self._int_lock_minutes: int = int_lock_minutes
        self._int_session_token_hours: int = int_session_token_hours

    # endregion Constructor & Special Methods

    # region Public Methods

    @staticmethod
    def normalize_user_name(str_user_name: str) -> str:
        """Return the stored form of a user name: NFKC, trimmed and lowercase.

        NFKC runs first, so full-width letters and spaces match their ASCII
        forms before trimming and lowercasing.
        """
        return unicodedata.normalize("NFKC", str_user_name).strip().lower()

    @staticmethod
    def normalize_password(str_password: str) -> str:
        """Return the NFKC form used for hashing and verifying; spaces are kept."""
        return unicodedata.normalize("NFKC", str_password)

    @staticmethod
    def validate_new_password(str_password: str) -> str:
        """Return the normalized password or reject lengths outside the login contract."""
        _str_normalized: str = SignInPolicy.normalize_password(str_password)
        if len(str_password) > 128 or not 8 <= len(_str_normalized) <= 128:
            raise ValueError(
                "Password must contain 8 to 128 characters after normalization."
            )
        return _str_normalized

    @staticmethod
    def is_locked(account_state: SignInAccountState) -> bool:
        """Return whether the account is locked, for any lock reason."""
        return account_state.user_status is EnumUserStatus.LOCKED

    @staticmethod
    def can_sign_in(account_state: SignInAccountState) -> bool:
        """Return whether the account status allows signing in."""
        return account_state.user_status is EnumUserStatus.ACTIVE

    @staticmethod
    def release_expired_lock(
        account_state: SignInAccountState, dt_now: datetime
    ) -> bool:
        """Lift a failed-sign-in lock whose period has ended; return whether it did.

        Only TOO_MANY_FAILED_SIGN_INS lifts itself. Locks set by an admin, or
        without lock_until_at, stay until an admin removes them.
        """
        if (
            account_state.user_status is not EnumUserStatus.LOCKED
            or account_state.lock_reason
            is not EnumUserLockReason.TOO_MANY_FAILED_SIGN_INS
            or account_state.lock_until_at is None
            or account_state.lock_until_at > dt_now
        ):
            return False
        account_state.user_status = EnumUserStatus.ACTIVE
        account_state.lock_reason = None
        account_state.lock_at = None
        account_state.lock_until_at = None
        account_state.failed_sign_in_count = 0
        return True

    def record_failed_sign_in(
        self, account_state: SignInAccountState, dt_now: datetime
    ) -> bool:
        """Count a wrong password; return whether the state changed.

        A locked account is not counted. An Active account is locked when
        the count reaches the limit. PendingVerification and Closed accounts
        only count: locking them would later unlock them as Active, skipping
        email verification or reopening a closed account.
        """
        if self.is_locked(account_state):
            return False
        account_state.failed_sign_in_count += 1
        if (
            account_state.user_status is EnumUserStatus.ACTIVE
            and account_state.failed_sign_in_count >= self._int_max_failed_count
        ):
            account_state.user_status = EnumUserStatus.LOCKED
            account_state.lock_reason = EnumUserLockReason.TOO_MANY_FAILED_SIGN_INS
            account_state.lock_at = dt_now
            account_state.lock_until_at = dt_now + timedelta(
                minutes=self._int_lock_minutes
            )
        return True

    @staticmethod
    def record_successful_sign_in(account_state: SignInAccountState) -> bool:
        """Reset the consecutive failure count; return whether it changed."""
        if account_state.failed_sign_in_count == 0:
            return False
        account_state.failed_sign_in_count = 0
        return True

    def get_session_expire_at(self, dt_now: datetime) -> datetime:
        """Return when a session issued at dt_now expires, in whole seconds.

        Using the session never extends it.
        """
        return (dt_now + timedelta(hours=self._int_session_token_hours)).replace(
            microsecond=0
        )

    # endregion Public Methods
