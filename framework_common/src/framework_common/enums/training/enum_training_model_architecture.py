"""Base model architectures the training step knows how to adapt."""

from enum import Enum


class EnumTrainingModelArchitecture(Enum):
    """Identify a base model architecture by its transformers model_type.

    Values are the top-level model_type of the base model's config.json, so a
    local copy maps to its architecture without loading any weights. Members
    are added only for base models actually trained.
    """

    # region Constants

    QWEN3: str = "qwen3"
    QWEN3_5: str = "qwen3_5"

    # endregion Constants
