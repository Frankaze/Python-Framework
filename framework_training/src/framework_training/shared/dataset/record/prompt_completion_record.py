"""Prompt and completion record used by completion-only supervised fine-tuning."""

from dataclasses import dataclass
from typing import ClassVar

from framework_common.enums.training.enum_training_data_type import (
    EnumTrainingDataType,
)
from framework_training.shared.dataset.record.dataset_record_base import (
    DatasetRecordBase,
)


@dataclass(frozen=True, kw_only=True)
class PromptCompletionRecord(DatasetRecordBase):
    """Separate the question from the answer so loss is computed on the answer only."""

    # region Constants

    DATA_TYPE: ClassVar[EnumTrainingDataType] = EnumTrainingDataType.PROMPT_COMPLETION

    # endregion Constants

    # region Attributes

    prompt: list[dict[str, str]]
    completion: list[dict[str, str]]

    # endregion Attributes
