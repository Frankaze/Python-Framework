"""Paired preference record used by DPO, ORPO and reward model training."""

from dataclasses import dataclass
from typing import ClassVar

from framework_common.enums.training.enum_training_data_type import (
    EnumTrainingDataType,
)
from framework_training.shared.dataset.record.dataset_record_base import (
    DatasetRecordBase,
)


@dataclass(frozen=True, kw_only=True)
class PreferenceRecord(DatasetRecordBase):
    """Pair a preferred answer with a rejected answer to the same prompt."""

    # region Constants

    DATA_TYPE: ClassVar[EnumTrainingDataType] = EnumTrainingDataType.PREFERENCE

    # endregion Constants

    # region Attributes

    prompt: list[dict[str, str]]
    chosen: list[dict[str, str]]
    rejected: list[dict[str, str]]

    # endregion Attributes
