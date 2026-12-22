"""Access levels shared by applications with signed-in users."""

from enum import Enum


class EnumAccessLevel(Enum):
    """Rank callers from anonymous visitors to back-office administrators.

    Members are declared from the lowest to the highest level, and a higher
    level includes every permission of the lower ones. GUEST represents a
    caller who is not signed in; it is never stored on a user record.
    """

    # region Constants

    GUEST: str = "Guest"
    STANDARD: str = "Standard"
    ADMIN: str = "Admin"

    # endregion Constants

    # region Public Methods

    def is_at_least(self, enm_access_level: "EnumAccessLevel") -> bool:
        """Return whether this access level meets or exceeds enm_access_level."""
        _lst_enm_access_levels: list[EnumAccessLevel] = list(EnumAccessLevel)
        return _lst_enm_access_levels.index(self) >= _lst_enm_access_levels.index(
            enm_access_level
        )

    # endregion Public Methods
