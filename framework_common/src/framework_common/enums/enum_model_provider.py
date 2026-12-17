"""Inference providers and compatible protocols that host AI models."""

from enum import Enum


class EnumModelProvider(Enum):
    """Identify the inference provider or compatible API protocol."""

    # region Constants

    OLLAMA: str = "Ollama"
    OPENAI_COMPATIBLE: str = "OpenAiCompatible"

    # endregion Constants
