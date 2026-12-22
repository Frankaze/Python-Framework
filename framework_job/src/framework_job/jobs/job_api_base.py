"""Base for jobs that call an HTTP API."""

import json
from email.message import Message
from http.client import HTTPException, HTTPResponse, IncompleteRead
from math import isfinite
from urllib.error import HTTPError, URLError
from urllib.parse import SplitResult, urlencode, urlsplit, urlunsplit
from urllib.request import (
    HTTPRedirectHandler,
    OpenerDirector,
    Request,
    build_opener,
)

from framework_common.enums.job.enum_job_execution_status import (
    EnumJobExecutionStatus,
)
from framework_job.jobs.job_base import JobBase
from framework_job.viewmodels.vmjb_execution import (
    VmjbExecutionContext,
    VmjbExecutionResult,
)


class JobApiBase(JobBase):
    """Send one request and judge the job by its response.

    The defaults send a POST without a body and treat any 2xx status as
    success. Override the hooks when an API needs parameters, or when its
    status alone does not prove that the work completed, such as 202.
    Redirects are refused so that credentials never reach another host.
    """

    # region Constants

    MAX_RESPONSE_BYTES: int = 1_048_576

    # endregion Constants

    # region Properties

    @property
    def http_method(self) -> str:
        """Return the request method; override for anything other than POST."""
        return "POST"

    @property
    def timeout(self) -> float:
        return self._flt_timeout

    # endregion Properties

    # region Constructor & Special Methods

    def __init__(self, flt_timeout: float = 30.0) -> None:
        if not isfinite(flt_timeout) or flt_timeout <= 0:
            raise ValueError("The API job timeout must be a positive finite number.")
        self._flt_timeout: float = flt_timeout
        self._opener: OpenerDirector = build_opener(JobApiBase._RejectRedirectHandler)

    # endregion Constructor & Special Methods

    # region Public Methods

    def execute(
        self,
        vmjb_context: VmjbExecutionContext,
        *,
        str_api_url: str | None = None,
        dic_headers: dict[str, str] | None = None,
    ) -> VmjbExecutionResult:
        """Call the API; the scheduler supplies its URL and credentials.

        They are arguments instead of instance fields so that concurrent
        executions cannot mix them up.
        """
        _request: Request = self._build_request(
            vmjb_context, self.validate_api_url(str_api_url), dic_headers or {}
        )
        try:
            _int_status_code: int
            _str_response: str | None
            _int_status_code, _str_response = self._send(_request)
        except TimeoutError:
            return self._create_timeout_result(vmjb_context)
        except URLError as _exc_url:
            if isinstance(_exc_url.reason, TimeoutError):
                return self._create_timeout_result(vmjb_context)
            return self._create_failed_result(
                vmjb_context, "The API could not be reached."
            )
        except (OSError, HTTPException):
            return self._create_failed_result(
                vmjb_context,
                "The connection was lost before a complete response arrived. "
                "The remote execution result is unconfirmed.",
            )
        return self._evaluate_response(vmjb_context, _int_status_code, _str_response)

    @staticmethod
    def validate_api_url(str_api_url: str | None) -> str:
        """Return the URL, requiring an absolute http(s) URL with a host."""
        _str_api_url: str = (str_api_url or "").strip()
        _splr_url: SplitResult = urlsplit(_str_api_url)
        if _splr_url.scheme not in ("http", "https") or not _splr_url.hostname:
            raise ValueError("An API job requires an absolute http(s) api_url.")
        return _str_api_url

    # endregion Public Methods

    # region Internal Methods

    def _build_query_params(self, vmjb_context: VmjbExecutionContext) -> dict[str, str]:
        """Return query parameters appended to the URL; none by default."""
        return {}

    def _build_body(
        self, vmjb_context: VmjbExecutionContext
    ) -> dict[str, object] | None:
        """Return the JSON request body; none by default."""
        return None

    def _evaluate_response(
        self,
        vmjb_context: VmjbExecutionContext,
        int_status_code: int,
        str_response: str | None,
    ) -> VmjbExecutionResult:
        """Judge a received response of any status; 2xx succeeds by default."""
        return VmjbExecutionResult(
            status=(
                EnumJobExecutionStatus.SUCCEEDED
                if 200 <= int_status_code < 300
                else EnumJobExecutionStatus.FAILED
            ),
            response=str_response,
            result_summary=f"HTTP {int_status_code}",
        )

    def _build_request(
        self,
        vmjb_context: VmjbExecutionContext,
        str_api_url: str,
        dic_headers: dict[str, str],
    ) -> Request:
        """Combine the URL, hooks and credentials into one request."""
        _splr_url: SplitResult = urlsplit(str_api_url)
        _str_params: str = urlencode(self._build_query_params(vmjb_context))
        _str_query: str = "&".join(filter(None, (_splr_url.query, _str_params)))
        _dic_headers: dict[str, str] = {"Accept": "application/json"}
        _dic_body: dict[str, object] | None = self._build_body(vmjb_context)
        _byt_body: bytes | None = None
        if _dic_body is not None:
            _byt_body = json.dumps(_dic_body, ensure_ascii=False).encode("utf-8")
            _dic_headers["Content-Type"] = "application/json"
        return Request(
            urlunsplit(_splr_url._replace(query=_str_query, fragment="")),
            data=_byt_body,
            headers={**_dic_headers, **dic_headers},
            method=self.http_method,
        )

    def _send(self, request: Request) -> tuple[int, str | None]:
        """Return the status and body of any HTTP response, including errors."""
        try:
            _response: HTTPResponse
            with self._opener.open(request, timeout=self.timeout) as _response:
                return _response.status, self._read_text(_response, _response.headers)
        except HTTPError as _exc_http:
            with _exc_http:
                try:
                    return _exc_http.code, self._read_text(_exc_http, _exc_http.headers)
                except (OSError, HTTPException):
                    # The status is known; drop a body that did not arrive intact.
                    return _exc_http.code, None

    def _read_text(
        self, response: HTTPResponse | HTTPError, headers: Message
    ) -> str | None:
        """Read a bounded body in its declared charset; empty becomes None.

        A body that ends before its Content-Length raises IncompleteRead, because
        http.client returns the partial bytes silently for a bounded read.
        """
        # http.client leaves the length None when no body length applies, such as
        # for chunked responses. HTTPError proxies it from the wrapped response.
        _int_expected_length: int | None = getattr(response, "length", None)
        _byt_body: bytes = response.read(self.MAX_RESPONSE_BYTES + 1)
        if len(_byt_body) > self.MAX_RESPONSE_BYTES:
            _byt_body = _byt_body[: self.MAX_RESPONSE_BYTES]
            self._logger.warning(
                "Truncated API job response limit_bytes=%d", self.MAX_RESPONSE_BYTES
            )
        elif _int_expected_length is not None and (
            len(_byt_body) < _int_expected_length
        ):
            raise IncompleteRead(_byt_body, _int_expected_length - len(_byt_body))
        if not _byt_body:
            return None
        try:
            return _byt_body.decode(
                headers.get_content_charset("utf-8"), errors="replace"
            )
        except LookupError:
            return _byt_body.decode("utf-8", errors="replace")

    def _create_timeout_result(
        self, vmjb_context: VmjbExecutionContext
    ) -> VmjbExecutionResult:
        """Report a timeout, after which the remote work may still complete."""
        return self._create_failed_result(
            vmjb_context,
            f"The request timed out after {self.timeout:g} seconds. "
            "The remote execution result is unconfirmed.",
        )

    def _create_failed_result(
        self, vmjb_context: VmjbExecutionContext, str_summary: str
    ) -> VmjbExecutionResult:
        """Log the exception being handled and report a missing response."""
        self._logger.exception(
            "API job request failed execution_id=%d key=%s",
            vmjb_context.execution_id,
            vmjb_context.job_key,
        )
        return VmjbExecutionResult(
            status=EnumJobExecutionStatus.FAILED, result_summary=str_summary
        )

    # endregion Internal Methods

    # region Nested Classes

    class _RejectRedirectHandler(HTTPRedirectHandler):
        """Leave a redirect unfollowed so it is reported as its 3xx status."""

        # region Public Methods

        def redirect_request(
            self,
            req: Request,
            fp: object,
            code: int,
            msg: str,
            headers: object,
            newurl: str,
        ) -> Request | None:
            return None

        # endregion Public Methods

    # endregion Nested Classes
