"""Stepwise supervision sample used by process reward model training."""

from dataclasses import dataclass
from typing import ClassVar

from framework_common.enums.training.enum_training_data_type import (
    EnumTrainingDataType,
)
from framework_training.shared.datasets.samples.sample_base import (
    SampleBase,
)


@dataclass(frozen=True, kw_only=True)
class SmplStepwiseSupervision(SampleBase):
    """Label each reasoning step; TRL supports only the standard text form here."""

    # region Constants

    DATA_TYPE: ClassVar[EnumTrainingDataType] = (
        EnumTrainingDataType.STEPWISE_SUPERVISION
    )

    # endregion Constants

    # region Attributes

    prompt: str
    completions: list[str]
    labels: list[bool]

    # endregion Attributes
