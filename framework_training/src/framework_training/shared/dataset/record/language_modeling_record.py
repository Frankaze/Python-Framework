"""Complete conversation record used by supervised fine-tuning."""

from dataclasses import dataclass
from inspect import signature
from typing import ClassVar

from framework_common.enums.training.enum_training_data_type import (
    EnumTrainingDataType,
)
from framework_common.errors.standalones.validation.value_validation_error import (
    ValueValidationFormatError,
)
from framework_training.shared.dataset.record.dataset_record_base import (
    DatasetRecordBase,
)
from framework_training.shared.dataset.record.prompt_completion_record import (
    PromptCompletionRecord,
)

STR_ASSISTANT_ROLE: str = "assistant"
STR_EXPECTED_MESSAGES_FORMAT: str = "one or more prompt messages, then one assistant"


@dataclass(frozen=True, kw_only=True)
class LanguageModelingRecord(DatasetRecordBase):
    """Hold system, user and assistant messages; the model learns the whole reply."""

    # region Constants

    DATA_TYPE: ClassVar[EnumTrainingDataType] = EnumTrainingDataType.LANGUAGE_MODELING

    # endregion Constants

    # region Attributes

    messages: list[dict[str, str]]

    # endregion Attributes

    # region Public Methods

    def to_prompt_completion(self) -> PromptCompletionRecord:
        """Split the last assistant message from the prompt for answer-only loss.

        Only the final assistant message becomes the completion; earlier
        messages, including any earlier assistant turns, stay in the prompt and
        are not trained on. kind, group and a copy of meta are kept.
        """
        if (
            len(self.messages) < 2
            or self.messages[-1].get("role") != STR_ASSISTANT_ROLE
        ):
            raise ValueValidationFormatError(
                obj_field=signature(LanguageModelingRecord).parameters["messages"],
                obj_actual=self.messages,
                obj_expected_format=STR_EXPECTED_MESSAGES_FORMAT,
            )
        return PromptCompletionRecord(
            kind=self.kind,
            group=self.group,
            meta=dict(self.meta),
            prompt=list(self.messages[:-1]),
            completion=[self.messages[-1]],
        )

    # endregion Public Methods
