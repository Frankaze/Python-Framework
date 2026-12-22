"""Group failures of a request sent to an AI model provider."""

from framework_common.errors.error_base import ErrorBase
from framework_common.errors.error_container_base import ErrorContainerBase


class ModelInferenceError(ErrorContainerBase):
    """Expose structured model call failures without display messages.

    Every error keeps the exact response text when one arrived, so callers can
    record what the provider returned even when the call failed.
    """

    # region Nested Classes

    class ProviderError(ErrorBase):
        """Carry the raw provider response text shared by model call failures."""

        # region Properties

        @property
        def response_content(self) -> str | None:
            return self._str_response_content

        # endregion Properties

        # region Constructor & Special Methods

        def __init__(self, str_response_content: str | None = None) -> None:
            super().__init__()
            self._str_response_content: str | None = str_response_content

        # endregion Constructor & Special Methods

    class RequestTimeoutError(ProviderError):
        """Report a provider that did not answer within the allowed time."""

    class ProviderUnavailableError(ProviderError):
        """Report a provider that refused or dropped the connection."""

    class HttpStatusError(ProviderError):
        """Report a provider that answered with a non-success HTTP status."""

        # region Properties

        @property
        def status_code(self) -> int:
            return self._int_status_code

        # endregion Properties

        # region Constructor & Special Methods

        def __init__(
            self, int_status_code: int, str_response_content: str | None
        ) -> None:
            super().__init__(str_response_content)
            self._int_status_code: int = int_status_code

        # endregion Constructor & Special Methods

    class ResponseInvalidError(ProviderError):
        """Report a provider response envelope that does not follow its protocol."""

        # region Properties

        @property
        def reason(self) -> str:
            return self._str_reason

        # endregion Properties

        # region Constructor & Special Methods

        def __init__(self, str_reason: str, str_response_content: str | None) -> None:
            super().__init__(str_response_content)
            self._str_reason: str = str_reason

        # endregion Constructor & Special Methods

    class OutputInvalidError(ErrorBase):
        """Report model output text that does not match the prompt's schema."""

        # region Properties

        @property
        def reason(self) -> str:
            return self._str_reason

        # endregion Properties

        # region Constructor & Special Methods

        def __init__(self, str_reason: str) -> None:
            super().__init__()
            self._str_reason: str = str_reason

        # endregion Constructor & Special Methods

    # endregion Nested Classes
