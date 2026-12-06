"""Prompt-only record used by online reinforcement learning and generation."""

from dataclasses import dataclass

from framework_common.enums.training.enum_training_data_type import (
    EnumTrainingDataType,
)
from framework_training.dataset.dataset_record_base import DatasetRecordBase


@dataclass(frozen=True, kw_only=True)
class PromptOnlyRecord(DatasetRecordBase):
    """Hold only the question; a reward function scores the generated answers."""

    # region Attributes

    prompt: list[dict[str, str]]

    # endregion Attributes

    # region Properties

    @property
    def data_type(self) -> EnumTrainingDataType:
        return EnumTrainingDataType.PROMPT_ONLY

    # endregion Properties
