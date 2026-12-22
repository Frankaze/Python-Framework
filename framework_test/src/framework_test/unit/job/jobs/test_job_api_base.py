"""Offline unit tests for the API job base; no network is used."""

import io
import json
from datetime import UTC, datetime
from email.message import Message
from http.client import HTTPResponse, RemoteDisconnected
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request

import pytest

from framework_common.enums.job.enum_job_execution_status import (
    EnumJobExecutionStatus,
)
from framework_common.enums.job.enum_job_trigger_type import EnumJobTriggerType
from framework_job.jobs.job_api_base import JobApiBase
from framework_job.viewmodels.vmjb_execution import (
    VmjbExecutionContext,
    VmjbExecutionResult,
)
from framework_test.support.fakes.source.fake_url_opener import FakeOpener

# region Constants

API_URL: str = "http://api.test/item/crawl"
CONTEXT: VmjbExecutionContext = VmjbExecutionContext(
    execution_id=101,
    job_key="crawl",
    trigger_type=EnumJobTriggerType.MANUAL,
    schedule_at=None,
    start_at=datetime(2026, 1, 2, tzinfo=UTC),
)

# endregion Constants

# region Internal Methods


class _JobCustom(JobApiBase):
    """Override every hook."""

    # region Properties

    @property
    def http_method(self) -> str:
        return "PUT"

    # endregion Properties

    # region Internal Methods

    def _build_query_params(self, vmjb_context: VmjbExecutionContext) -> dict[str, str]:
        return {"market": "A&B"}

    def _build_body(self, vmjb_context: VmjbExecutionContext) -> dict[str, object]:
        return {"key": vmjb_context.job_key}

    def _evaluate_response(
        self,
        vmjb_context: VmjbExecutionContext,
        int_status_code: int,
        str_response: str | None,
    ) -> VmjbExecutionResult:
        return VmjbExecutionResult(
            status=EnumJobExecutionStatus.FAILED,
            response=str_response,
            result_summary=f"accepted only: {int_status_code}",
        )

    # endregion Internal Methods


class _FakeSocket:
    """Feed raw bytes to a real HTTPResponse; the end of bytes is a disconnect."""

    # region Constructor & Special Methods

    def __init__(self, byt_raw: bytes) -> None:
        self._byt_raw: bytes = byt_raw

    # endregion Constructor & Special Methods

    # region Public Methods

    def makefile(self, str_mode: str) -> io.BytesIO:
        return io.BytesIO(self._byt_raw)

    # endregion Public Methods


def _create_response(
    str_status: str, str_header: str, byt_body: bytes, str_method: str = "POST"
) -> HTTPResponse:
    """Parse a raw response with http.client, keeping its real read behavior."""
    _response: HTTPResponse = HTTPResponse(
        _FakeSocket(
            f"HTTP/1.1 {str_status}\r\n{str_header}\r\n\r\n".encode() + byt_body
        ),
        method=str_method,
    )
    _response.begin()
    return _response


def _execute(
    monkeypatch: pytest.MonkeyPatch,
    fake_opener: FakeOpener,
    job_api: JobApiBase | None = None,
    str_api_url: str | None = API_URL,
) -> VmjbExecutionResult:
    """Run a job whose urllib opener is replaced by the fake."""
    _job_api: JobApiBase = job_api or JobApiBase()
    monkeypatch.setattr(_job_api, "_opener", fake_opener)
    return _job_api.execute(
        CONTEXT, str_api_url=str_api_url, dic_headers={"Authorization": "Bearer t"}
    )


# endregion Internal Methods

# region Test

# region __init__


@pytest.mark.unit
@pytest.mark.parametrize("flt_timeout", [0.0, -1.0, float("inf"), float("nan")])
def test_init_rejects_invalid_timeout(flt_timeout: float) -> None:
    """Require a timeout that always ends the request."""
    with pytest.raises(ValueError):
        JobApiBase(flt_timeout)


# endregion __init__

# region execute


@pytest.mark.unit
@pytest.mark.parametrize("int_status", [200, 202, 204])
def test_execute_succeeds_on_2xx(
    monkeypatch: pytest.MonkeyPatch, int_status: int
) -> None:
    """Send an authenticated POST and keep the response body."""
    _fake_opener: FakeOpener = FakeOpener(byt_body=b'{"n":1}', int_status=int_status)

    _vmjb_result: VmjbExecutionResult = _execute(
        monkeypatch, _fake_opener, JobApiBase(5.0)
    )

    assert _vmjb_result == VmjbExecutionResult(
        status=EnumJobExecutionStatus.SUCCEEDED,
        response='{"n":1}',
        result_summary=f"HTTP {int_status}",
    )
    _request: Request
    _flt_timeout: float
    _request, _flt_timeout = _fake_opener.requests[0]
    assert _request.full_url == API_URL
    assert _request.get_method() == "POST"
    assert _request.data is None
    assert _request.get_header("Authorization") == "Bearer t"
    assert _flt_timeout == 5.0


@pytest.mark.unit
def test_execute_applies_hooks(monkeypatch: pytest.MonkeyPatch) -> None:
    """Use the overridden method, query, body and judgement."""
    _fake_opener: FakeOpener = FakeOpener(byt_body=b"queued", int_status=202)

    _vmjb_result: VmjbExecutionResult = _execute(
        monkeypatch, _fake_opener, _JobCustom(), f"{API_URL}?batch=1"
    )

    _request: Request = _fake_opener.requests[0][0]
    assert _request.full_url == f"{API_URL}?batch=1&market=A%26B"
    assert _request.get_method() == "PUT"
    assert json.loads(_request.data) == {"key": "crawl"}
    assert _request.get_header("Content-type") == "application/json"
    assert _vmjb_result.status is EnumJobExecutionStatus.FAILED
    assert _vmjb_result.result_summary == "accepted only: 202"


@pytest.mark.unit
@pytest.mark.parametrize("int_status", [302, 404, 500])
@pytest.mark.parametrize(
    ("byt_body", "str_expected"), [(b'{"code":"X"}', '{"code":"X"}'), (b"", None)]
)
def test_execute_fails_on_http_error_and_keeps_body(
    monkeypatch: pytest.MonkeyPatch,
    int_status: int,
    byt_body: bytes,
    str_expected: str | None,
) -> None:
    """Record the error body of a refused redirect, 4xx or 5xx."""
    _exc_http: HTTPError = HTTPError(
        API_URL, int_status, "err", Message(), io.BytesIO(byt_body)
    )

    _vmjb_result: VmjbExecutionResult = _execute(
        monkeypatch, FakeOpener(exc_error=_exc_http)
    )

    assert _vmjb_result == VmjbExecutionResult(
        status=EnumJobExecutionStatus.FAILED,
        response=str_expected,
        result_summary=f"HTTP {int_status}",
    )


@pytest.mark.unit
@pytest.mark.parametrize(
    ("exc_error", "str_expected", "bol_is_unconfirmed"),
    [
        (TimeoutError(), "timed out after 30 seconds", True),
        (URLError(TimeoutError()), "timed out after 30 seconds", True),
        (RemoteDisconnected(), "connection was lost", True),
        (URLError(ConnectionRefusedError()), "could not be reached", False),
    ],
)
def test_execute_fails_without_response(
    monkeypatch: pytest.MonkeyPatch,
    exc_error: Exception,
    str_expected: str,
    bol_is_unconfirmed: bool,
) -> None:
    """State that the remote result is unknown once a request may have arrived."""
    _vmjb_result: VmjbExecutionResult = _execute(
        monkeypatch, FakeOpener(exc_error=exc_error)
    )

    assert _vmjb_result.status is EnumJobExecutionStatus.FAILED
    assert _vmjb_result.response is None
    assert str_expected in _vmjb_result.result_summary
    assert (
        "remote execution result is unconfirmed" in _vmjb_result.result_summary
    ) is bol_is_unconfirmed


@pytest.mark.unit
@pytest.mark.parametrize(
    ("str_header", "byt_body"),
    [
        ("Content-Length: 10", b"abc"),
        ("Content-Length: 10", b""),
        ("Transfer-Encoding: chunked", b"a\r\nabc"),
    ],
)
def test_execute_fails_on_incomplete_response(
    monkeypatch: pytest.MonkeyPatch, str_header: str, byt_body: bytes
) -> None:
    """Fail a 200 whose connection ended before the declared body arrived."""
    _fake_opener: FakeOpener = FakeOpener()
    _response: HTTPResponse = _create_response("200 OK", str_header, byt_body)
    monkeypatch.setattr(_fake_opener, "open", lambda *_, **__: _response)

    _vmjb_result: VmjbExecutionResult = _execute(monkeypatch, _fake_opener)

    assert _vmjb_result.status is EnumJobExecutionStatus.FAILED
    assert _vmjb_result.response is None
    assert "connection was lost before a complete response" in (
        _vmjb_result.result_summary
    )


@pytest.mark.unit
@pytest.mark.parametrize(
    ("str_status", "str_header", "byt_body", "str_method", "str_expected"),
    [
        ("200 OK", "Content-Length: 3", b"abc", "POST", "abc"),
        ("200 OK", "Content-Length: 0", b"", "POST", None),
        ("200 OK", "Connection: close", b"abc", "POST", "abc"),
        (
            "200 OK",
            "Transfer-Encoding: chunked",
            b"3\r\nabc\r\n0\r\n\r\n",
            "POST",
            "abc",
        ),
        ("204 No Content", "Content-Length: 10", b"", "POST", None),
        ("200 OK", "Content-Length: 10", b"", "HEAD", None),
        (
            "200 OK",
            f"Content-Length: {JobApiBase.MAX_RESPONSE_BYTES + 9}",
            b"x" * (JobApiBase.MAX_RESPONSE_BYTES + 9),
            "POST",
            "x" * JobApiBase.MAX_RESPONSE_BYTES,
        ),
    ],
    ids=["exact", "empty", "until-close", "chunked", "204", "head", "over-limit"],
)
def test_execute_accepts_complete_response(
    monkeypatch: pytest.MonkeyPatch,
    str_status: str,
    str_header: str,
    byt_body: bytes,
    str_method: str,
    str_expected: str | None,
) -> None:
    """Do not mistake a bodiless, unsized or truncated response for a short one."""
    _fake_opener: FakeOpener = FakeOpener()
    _response: HTTPResponse = _create_response(
        str_status, str_header, byt_body, str_method
    )
    monkeypatch.setattr(_fake_opener, "open", lambda *_, **__: _response)

    _vmjb_result: VmjbExecutionResult = _execute(monkeypatch, _fake_opener)

    assert _vmjb_result.status is EnumJobExecutionStatus.SUCCEEDED
    assert _vmjb_result.response == str_expected


@pytest.mark.unit
def test_execute_drops_incomplete_error_body(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the HTTP status but not an error body that was cut off."""
    _response: HTTPResponse = _create_response(
        "500 Internal Server Error", "Content-Length: 10", b"abc"
    )
    _exc_http: HTTPError = HTTPError(API_URL, 500, "err", _response.headers, _response)

    _vmjb_result: VmjbExecutionResult = _execute(
        monkeypatch, FakeOpener(exc_error=_exc_http)
    )

    assert _vmjb_result == VmjbExecutionResult(
        status=EnumJobExecutionStatus.FAILED, result_summary="HTTP 500"
    )


@pytest.mark.unit
@pytest.mark.parametrize(
    ("byt_body", "str_content_type", "str_expected"),
    [
        ("安妮".encode("big5"), "text/plain; charset=big5", "安妮"),
        ("安妮".encode(), "text/plain; charset=unknown", "安妮"),
        ("安妮".encode(), "text/plain", "安妮"),
    ],
)
def test_execute_decodes_declared_charset(
    monkeypatch: pytest.MonkeyPatch,
    byt_body: bytes,
    str_content_type: str,
    str_expected: str,
) -> None:
    """Fall back to UTF-8 for a missing or unknown charset."""
    _vmjb_result: VmjbExecutionResult = _execute(
        monkeypatch,
        FakeOpener(byt_body=byt_body, str_content_type=str_content_type),
    )

    assert _vmjb_result.response == str_expected


@pytest.mark.unit
def test_execute_truncates_large_response(monkeypatch: pytest.MonkeyPatch) -> None:
    """Bound the stored body without changing the outcome."""
    _vmjb_result: VmjbExecutionResult = _execute(
        monkeypatch, FakeOpener(byt_body=b"x" * (JobApiBase.MAX_RESPONSE_BYTES + 1))
    )

    assert _vmjb_result.status is EnumJobExecutionStatus.SUCCEEDED
    assert len(_vmjb_result.response) == JobApiBase.MAX_RESPONSE_BYTES


@pytest.mark.unit
@pytest.mark.parametrize("str_api_url", [None, "", "/item/crawl", "file:///etc/x"])
def test_execute_rejects_invalid_url(
    monkeypatch: pytest.MonkeyPatch, str_api_url: str | None
) -> None:
    """Never open a missing, relative or non-http URL."""
    _fake_opener: FakeOpener = FakeOpener()

    with pytest.raises(ValueError):
        _execute(monkeypatch, _fake_opener, str_api_url=str_api_url)

    assert _fake_opener.requests == []


@pytest.mark.unit
def test_execute_installs_redirect_refusal() -> None:
    """Keep credentials from following a redirect to another host."""
    _lst_handlers: list[HTTPRedirectHandler] = [
        _handler
        for _handler in JobApiBase()._opener.handlers
        if isinstance(_handler, HTTPRedirectHandler)
    ]

    assert len(_lst_handlers) == 1
    assert (
        _lst_handlers[0].redirect_request(
            Request(API_URL), None, 302, "Found", Message(), "http://other.test/"
        )
        is None
    )


# endregion execute

# endregion Test
