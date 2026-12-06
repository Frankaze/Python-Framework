"""Paired preference record used by DPO, ORPO and reward model training."""

from dataclasses import dataclass

from framework_common.enums.training.enum_training_data_type import (
    EnumTrainingDataType,
)
from framework_training.dataset.dataset_record_base import DatasetRecordBase


@dataclass(frozen=True, kw_only=True)
class PreferenceRecord(DatasetRecordBase):
    """Pair a preferred answer with a rejected answer to the same prompt."""

    # region Attributes

    prompt: list[dict[str, str]]
    chosen: list[dict[str, str]]
    rejected: list[dict[str, str]]

    # endregion Attributes

    # region Properties

    @property
    def data_type(self) -> EnumTrainingDataType:
        return EnumTrainingDataType.PREFERENCE

    # endregion Properties
