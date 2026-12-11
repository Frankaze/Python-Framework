"""Floating point precisions used for training computation."""

from enum import Enum


class EnumTrainingComputeDtype(Enum):
    """Identify the precision used for computation; values match torch dtype names."""

    # region Constants

    FLOAT32: str = "float32"
    FLOAT16: str = "float16"
    BFLOAT16: str = "bfloat16"

    # endregion Constants
