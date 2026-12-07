"""Audiences that may see user-created content besides its owner."""

from enum import Enum


class EnumContentVisibility(Enum):
    """Rank who may see content, from the narrowest to the widest audience.

    The owner always sees and manages the content; this value only decides who
    else may read it. MEMBERS_ONLY means any signed-in user, and PUBLIC also
    includes guests who are not signed in. FRIENDS_ONLY needs friendships and
    VIP_ONLY needs a membership plan; an application rejects a member until it
    can resolve that audience.
    """

    # region Constants

    PRIVATE: str = "Private"
    FRIENDS_ONLY: str = "FriendsOnly"
    VIP_ONLY: str = "VipOnly"
    MEMBERS_ONLY: str = "MembersOnly"
    PUBLIC: str = "Public"

    # endregion Constants
