"""Stepwise supervision record used by process reward model training."""

from dataclasses import dataclass
from typing import ClassVar

from framework_common.enums.training.enum_training_data_type import (
    EnumTrainingDataType,
)
from framework_training.shared.dataset.record.dataset_record_base import (
    DatasetRecordBase,
)


@dataclass(frozen=True, kw_only=True)
class StepwiseSupervisionRecord(DatasetRecordBase):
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
