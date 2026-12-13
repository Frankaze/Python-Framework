"""Shared helpers for project-specific training dataset synthesizers."""

from abc import ABC, abstractmethod

from framework_common.errors.standalones.validation.function_validation_error import (
    FunctionValidationNotImplementedError,
)
from framework_training.shared.dataset.record.dataset_record_base import (
    DatasetRecordBase,
)


class SynthesizerBase[TRecord: DatasetRecordBase](ABC):
    """Build conversational messages and template groups for dataset records.

    A synthesizer reads one data source and may produce several kinds. It does
    not read databases itself (services are injected by subclasses), write
    files, or split train/validation data.
    """

    # region Properties

    @property
    def system_prompt(self) -> str:
        return self._str_system_prompt

    # endregion Properties

    # region Constructor & Special Methods

    def __init__(self, str_system_prompt: str) -> None:
        self._str_system_prompt: str = str_system_prompt

    # endregion Constructor & Special Methods

    # region Public Methods

    @abstractmethod
    def synthesize(self) -> list[TRecord]:
        """Return every record of every kind in a stable order."""
        raise FunctionValidationNotImplementedError(
            typ_owner=type(self),
            fnc_method=SynthesizerBase.synthesize,
        )

    # endregion Public Methods

    # region Internal Methods

    def _build_prompt(self, str_user: str) -> list[dict[str, str]]:
        """Return the system and user messages that form a prompt."""
        return [
            {"role": "system", "content": self._str_system_prompt},
            {"role": "user", "content": str_user},
        ]

    def _build_reply(self, str_assistant: str) -> list[dict[str, str]]:
        """Return a single assistant message used as a completion or answer."""
        return [{"role": "assistant", "content": str_assistant}]

    def _build_messages(
        self, str_user: str, str_assistant: str
    ) -> list[dict[str, str]]:
        """Return a complete system, user and assistant conversation."""
        return [*self._build_prompt(str_user), *self._build_reply(str_assistant)]

    def _get_template_group(self, str_kind: str, int_template_index: int) -> str:
        """Return a group name so held-out validation tests unseen phrasings."""
        return f"{str_kind}.tpl_{int_template_index:02d}"

    # endregion Internal Methods
