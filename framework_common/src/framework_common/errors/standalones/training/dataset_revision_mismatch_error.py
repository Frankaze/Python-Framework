"""Report dataset content that no longer matches its manifest."""

from framework_common.errors.error_base import ErrorBase


class DatasetRevisionMismatchError(ErrorBase):
    """Carry the recorded and recomputed revisions without user-facing text."""

    # region Properties

    @property
    def expected_revision(self) -> str:
        return self._str_expected_revision

    @property
    def actual_revision(self) -> str:
        return self._str_actual_revision

    # endregion Properties

    # region Constructor & Special Methods

    def __init__(self, str_expected_revision: str, str_actual_revision: str) -> None:
        super().__init__()
        self._str_expected_revision: str = str_expected_revision
        self._str_actual_revision: str = str_actual_revision

    # endregion Constructor & Special Methods
