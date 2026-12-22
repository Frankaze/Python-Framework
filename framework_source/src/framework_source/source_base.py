"""Shared configuration for external sources."""

from framework_utility.log.logger_mixin import LoggerMixin


class SourceBase(LoggerMixin):
    """Store the timeout shared by external sources."""

    # region Properties

    @property
    def timeout(self) -> float:
        return self._flt_timeout

    # endregion Properties

    # region Constructor & Special Methods

    def __init__(self, flt_timeout: float = 30.0) -> None:
        self._flt_timeout: float = flt_timeout

    # endregion Constructor & Special Methods
