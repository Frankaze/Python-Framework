"""Reasons a user account is locked."""

from enum import Enum


class EnumUserLockReason(Enum):
    """Explain why an account is locked, which decides how it is unlocked.

    TOO_MANY_FAILED_SIGN_INS is set by the system after repeated wrong
    passwords and lifts itself when the lock period ends, so nobody can lock
    another person out for good by guessing. SUSPICIOUS protects an account
    that may be compromised or abused; an admin unlocks it after checking,
    usually with a password reset. POLICY_VIOLATION penalizes a breach of the
    terms of use, for a period or permanently. ADMINISTRATIVE_HOLD freezes an
    account for administrative reasons unrelated to its owner's behavior,
    such as a legal request or someone leaving a shared account.
    """

    # region Constants

    TOO_MANY_FAILED_SIGN_INS: str = "TooManyFailedSignIns"
    SUSPICIOUS: str = "Suspicious"
    POLICY_VIOLATION: str = "PolicyViolation"
    ADMINISTRATIVE_HOLD: str = "AdministrativeHold"

    # endregion Constants
