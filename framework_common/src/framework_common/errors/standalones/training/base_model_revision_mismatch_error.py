"""Report a local base model copy that is not the configured revision."""

from framework_common.errors.error_base import ErrorBase


class BaseModelRevisionMismatchError(ErrorBase):
    """Carry the configured revision and the revisions found without user-facing text."""

    # region Properties

    @property
    def expected_revision(self) -> str:
        return self._str_expected_revision

    @property
    def actual_revisions(self) -> tuple[str, ...]:
        return self._tpl_str_actual_revisions

    # endregion Properties

    # region Constructor & Special Methods

    def __init__(
        self, str_expected_revision: str, tpl_str_actual_revisions: tuple[str, ...]
    ) -> None:
        super().__init__()
        self._str_expected_revision: str = str_expected_revision
        self._tpl_str_actual_revisions: tuple[str, ...] = tpl_str_actual_revisions

    # endregion Constructor & Special Methods
