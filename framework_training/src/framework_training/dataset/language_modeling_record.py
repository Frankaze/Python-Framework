"""Complete conversation record used by supervised fine-tuning."""

from dataclasses import dataclass

from framework_common.enums.training.enum_training_data_type import (
    EnumTrainingDataType,
)
from framework_training.dataset.dataset_record_base import DatasetRecordBase


@dataclass(frozen=True, kw_only=True)
class LanguageModelingRecord(DatasetRecordBase):
    """Hold system, user and assistant messages; the model learns the whole reply."""

    # region Attributes

    messages: list[dict[str, str]]

    # endregion Attributes

    # region Properties

    @property
    def data_type(self) -> EnumTrainingDataType:
        return EnumTrainingDataType.LANGUAGE_MODELING

    # endregion Properties
