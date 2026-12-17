"""Thinking behavior modes requested from AI models."""

from enum import Enum


class EnumModelThinkingMode(Enum):
    """Identify whether a model answers directly or emits a thinking trace."""

    # region Constants

    DIRECT: str = "Direct"
    THINKING: str = "Thinking"

    # endregion Constants
