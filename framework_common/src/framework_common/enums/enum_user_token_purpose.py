"""Purposes of secrets issued to user accounts and stored as hashes."""

from enum import Enum


class EnumUserTokenPurpose(Enum):
    """Tell a sign-in session apart from one-time codes sent by email.

    Every purpose expires and is stored only as a hash. Only SESSION
    authenticates API requests; one-time codes are accepted only by the flow
    of their own purpose, so a link from an email can never call the API.

    SESSION is issued when a person signs in with a password and is revoked
    by signing out. EMAIL_VERIFICATION proves ownership of the account's
    mailbox and activates a pending account. PASSWORD_RESET lets a person
    who forgot the password set a new one. Both codes are single use: using
    one, or issuing a newer one of the same purpose, revokes it.

    Service account API keys are not tokens of this kind; they are stored
    separately because they are named and may never expire.
    """

    # region Constants

    SESSION: str = "Session"
    EMAIL_VERIFICATION: str = "EmailVerification"
    PASSWORD_RESET: str = "PasswordReset"

    # endregion Constants
