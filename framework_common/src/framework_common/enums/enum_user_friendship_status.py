"""Lifecycle states of a user friendship."""

from enum import Enum


class EnumUserFriendshipStatus(Enum):
    """Track a friendship request or an established relationship."""

    # region Constants

    PENDING: str = "Pending"
    ACCEPTED: str = "Accepted"
    DECLINED: str = "Declined"
    REMOVED: str = "Removed"

    # endregion Constants
