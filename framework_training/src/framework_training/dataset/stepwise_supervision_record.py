"""Stepwise supervision record used by process reward model training."""

from dataclasses import dataclass

from framework_common.enums.training.enum_training_data_type import (
    EnumTrainingDataType,
)
from framework_training.dataset.dataset_record_base import DatasetRecordBase


@dataclass(frozen=True, kw_only=True)
class StepwiseSupervisionRecord(DatasetRecordBase):
    """Label each reasoning step; TRL supports only the standard text form here."""

    # region Attributes

    prompt: str
    completions: list[str]
    labels: list[bool]

    # endregion Attributes

    # region Properties

    @property
    def data_type(self) -> EnumTrainingDataType:
        return EnumTrainingDataType.STEPWISE_SUPERVISION

    # endregion Properties
