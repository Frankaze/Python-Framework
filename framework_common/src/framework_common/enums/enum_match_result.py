"""Represent a match result from a participant's perspective."""

from enum import Enum


class EnumMatchResult(Enum):
    """Represent a match result from a participant's perspective."""

    # region Constants

    WIN: str = "Win"
    LOSS: str = "Loss"
    DRAW: str = "Draw"

    # endregion Constants
