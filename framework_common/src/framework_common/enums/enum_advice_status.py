"""Outcome states of a final advice result."""

from enum import Enum


class EnumAdviceStatus(Enum):
    """Record whether the final advice was produced, independent of model calls."""

    # region Constants

    SUCCEEDED: str = "Succeeded"
    FAILED: str = "Failed"

    # endregion Constants
