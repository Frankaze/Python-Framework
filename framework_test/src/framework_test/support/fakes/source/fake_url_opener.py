"""Offline fakes for a urllib opener and its response."""

import io
from urllib.request import Request


class FakeResponse(io.BytesIO):
    """Context-managed byte body like http.client.HTTPResponse."""


class FakeOpener:
    """Replace the urllib opener: return a body or raise, and record requests."""

    # region Properties

    @property
    def requests(self) -> list[tuple[Request, float]]:
        """Return every request and timeout passed to open() in call order."""
        return self._lst_tpl_requests

    # endregion Properties

    # region Constructor & Special Methods

    def __init__(
        self, *, byt_body: bytes | None = None, exc_error: BaseException | None = None
    ) -> None:
        self._byt_body: bytes | None = byt_body
        self._exc_error: BaseException | None = exc_error
        self._lst_tpl_requests: list[tuple[Request, float]] = []

    # endregion Constructor & Special Methods

    # region Public Methods

    def open(self, request: Request, timeout: float) -> FakeResponse:
        """Record the request, then raise the configured error or return the body.

        Callers use it as open(request, timeout=...) like OpenerDirector.open().
        """
        self._lst_tpl_requests.append((request, timeout))
        if self._exc_error is not None:
            raise self._exc_error
        return FakeResponse(self._byt_body or b"")

    # endregion Public Methods
