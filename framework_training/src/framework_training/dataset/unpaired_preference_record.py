"""Unpaired preference record used by KTO."""

from dataclasses import dataclass

from framework_common.enums.training.enum_training_data_type import (
    EnumTrainingDataType,
)
from framework_training.dataset.dataset_record_base import DatasetRecordBase


@dataclass(frozen=True, kw_only=True)
class UnpairedPreferenceRecord(DatasetRecordBase):
    """Mark a single answer as desirable (True) or undesirable (False)."""

    # region Attributes

    prompt: list[dict[str, str]]
    completion: list[dict[str, str]]
    label: bool

    # endregion Attributes

    # region Properties

    @property
    def data_type(self) -> EnumTrainingDataType:
        return EnumTrainingDataType.UNPAIRED_PREFERENCE

    # endregion Properties
