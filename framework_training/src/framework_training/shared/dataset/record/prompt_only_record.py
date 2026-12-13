"""Prompt-only record used by online reinforcement learning and generation."""

from dataclasses import dataclass
from typing import ClassVar

from framework_common.enums.training.enum_training_data_type import (
    EnumTrainingDataType,
)
from framework_training.shared.dataset.record.dataset_record_base import (
    DatasetRecordBase,
)


@dataclass(frozen=True, kw_only=True)
class PromptOnlyRecord(DatasetRecordBase):
    """Hold only the question; a reward function scores the generated answers."""

    # region Constants

    DATA_TYPE: ClassVar[EnumTrainingDataType] = EnumTrainingDataType.PROMPT_ONLY

    # endregion Constants

    # region Attributes

    prompt: list[dict[str, str]]

    # endregion Attributes
