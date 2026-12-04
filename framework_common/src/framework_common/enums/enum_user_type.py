"""Kinds of user accounts."""

from enum import Enum


class EnumUserType(Enum):
    """Tell who stands behind an account, which decides its required data.

    PERSONAL belongs to one person: email and password are required, and the
    account starts pending email verification. SYSTEM is used by scripts, jobs
    or internal sites: it has no email or password, signs in only with API
    keys, and is only ever Active or Locked. SHARED is one sign-in used by
    several people: it has a password but no email, starts Active, and an
    admin resets its password. Any type may hold any access level.
    """

    # region Constants

    PERSONAL: str = "Personal"
    SYSTEM: str = "System"
    SHARED: str = "Shared"

    # endregion Constants
