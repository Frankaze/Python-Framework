"""Inference services that host AI models."""

from enum import Enum


class EnumModelProvider(Enum):
    """Identify the inference service that runs a model, not its protocol."""

    # region Constants

    OLLAMA: str = "Ollama"

    # endregion Constants
