"""Unpaired preference sample used by KTO."""

from dataclasses import dataclass
from typing import ClassVar

from framework_common.enums.training.enum_training_data_type import (
    EnumTrainingDataType,
)
from framework_training.shared.datasets.samples.sample_base import (
    SampleBase,
)


@dataclass(frozen=True, kw_only=True)
class SmplUnpairedPreference(SampleBase):
    """Mark a single answer as desirable (True) or undesirable (False)."""

    # region Constants

    DATA_TYPE: ClassVar[EnumTrainingDataType] = EnumTrainingDataType.UNPAIRED_PREFERENCE

    # endregion Constants

    # region Attributes

    prompt: list[dict[str, str]]
    completion: list[dict[str, str]]
    label: bool

    # endregion Attributes
