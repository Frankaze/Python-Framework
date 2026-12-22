"""Request timing settings for external data sources."""

from framework_source.source_base import SourceBase


class SourceDataBase(SourceBase):
    """Store the interval between requests made by a data client."""

    # region Properties

    @property
    def request_interval(self) -> float:
        return self._flt_request_interval

    # endregion Properties

    # region Constructor & Special Methods

    def __init__(
        self,
        flt_timeout: float = 30.0,
        flt_request_interval: float = 1.0,
    ) -> None:
        super().__init__(flt_timeout)
        self._flt_request_interval: float = flt_request_interval

    # endregion Constructor & Special Methods
