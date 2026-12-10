"""Report a kind with too few groups to split into train and validation."""

from framework_common.errors.error_base import ErrorBase


class DatasetKindGroupInsufficientError(ErrorBase):
    """Carry the kind and its group counts without user-facing text."""

    # region Properties

    @property
    def kind(self) -> str:
        return self._str_kind

    @property
    def group_count(self) -> int:
        return self._int_group_count

    @property
    def minimum_group_count(self) -> int:
        return self._int_minimum_group_count

    # endregion Properties

    # region Constructor & Special Methods

    def __init__(
        self, str_kind: str, int_group_count: int, int_minimum_group_count: int
    ) -> None:
        super().__init__()
        self._str_kind: str = str_kind
        self._int_group_count: int = int_group_count
        self._int_minimum_group_count: int = int_minimum_group_count

    # endregion Constructor & Special Methods
