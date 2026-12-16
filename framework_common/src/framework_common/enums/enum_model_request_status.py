"""Outcome states of a request sent to an AI model."""

from enum import Enum


class EnumModelRequestStatus(Enum):
    """Record how a model request ended."""

    # region Constants

    SUCCEEDED: str = "Succeeded"
    FAILED: str = "Failed"
    CANCELLED: str = "Cancelled"

    # endregion Constants
