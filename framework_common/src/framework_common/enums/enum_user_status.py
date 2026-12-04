"""Lifecycle states of user accounts."""

from enum import Enum


class EnumUserStatus(Enum):
    """Decide whether an account may sign in and call the API.

    Only ACTIVE may sign in or use API keys. PENDING_VERIFICATION is a new
    Personal account waiting for its email to be verified. LOCKED is blocked
    by the system or an admin; the lock reason says why and how it is lifted.
    CLOSED was closed at the owner's request; the account still exists, unlike
    a soft-deleted one. An administrator lock or closing revokes the
    account's sessions; a TOO_MANY_FAILED_SIGN_INS lock does not, because the
    caller resolver already rejects sessions while the account is locked.
    Email verification and password reset are flows, not states: a reset
    state would let anyone lock another person out by requesting a reset.
    """

    # region Constants

    PENDING_VERIFICATION: str = "PendingVerification"
    ACTIVE: str = "Active"
    LOCKED: str = "Locked"
    CLOSED: str = "Closed"

    # endregion Constants
