"""In-memory fake for the API credential provider."""


class FakeProviderApiAuth:
    """Return a new token on every call, or raise the configured error."""

    # region Constructor & Special Methods

    def __init__(self, exc_error: Exception | None = None) -> None:
        self._exc_error: Exception | None = exc_error
        self._int_call_count: int = 0

    # endregion Constructor & Special Methods

    # region Public Methods

    def get_headers(self) -> dict[str, str]:
        """Return a bearer header numbered by call, starting at token-1."""
        self._int_call_count += 1
        if self._exc_error is not None:
            raise self._exc_error
        return {"Authorization": f"Bearer token-{self._int_call_count}"}

    # endregion Public Methods
