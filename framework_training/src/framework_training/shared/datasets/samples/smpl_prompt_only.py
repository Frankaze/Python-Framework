"""Prompt-only sample used by online reinforcement learning and generation."""

from dataclasses import dataclass
from typing import ClassVar

from framework_common.enums.training.enum_training_data_type import (
    EnumTrainingDataType,
)
from framework_training.shared.datasets.samples.sample_base import (
    SampleBase,
)


@dataclass(frozen=True, kw_only=True)
class SmplPromptOnly(SampleBase):
    """Hold only the question; a reward function scores the generated answers."""

    # region Constants

    DATA_TYPE: ClassVar[EnumTrainingDataType] = EnumTrainingDataType.PROMPT_ONLY

    # endregion Constants

    # region Attributes

    prompt: list[dict[str, str]]

    # endregion Attributes
