"""Contract for supplying API credentials to jobs."""

from typing import Protocol


class ProviderApiAuthProtocol(Protocol):
    """Supply the authentication headers of API jobs."""

    # region Public Methods

    def get_headers(self) -> dict[str, str]:
        """Return the headers for one request; called for every API execution."""
        ...

    # endregion Public Methods
