"""Offline unit tests for the OpenAI-compatible model provider; no network is used."""

import asyncio
import io
import json
from email.message import Message
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request

import pytest

from framework_common.enums.enum_model_provider import EnumModelProvider
from framework_common.enums.enum_model_thinking_mode import EnumModelThinkingMode
from framework_common.errors.containers.model_inference_error import (
    ModelInferenceError,
)
from framework_source.intelligence.models.sm_model_inference import (
    SmModelInferenceRequest,
    SmModelInferenceResponse,
    SmModelMessage,
)
from framework_source.intelligence.providers.openai_compatible.src_openai_compatible import (
    SrcOpenAiCompatible,
)
from framework_test.support.fakes.source.fake_url_opener import FakeOpener

# region Constants

BASE_URL: str = "http://127.0.0.1:30000"
REMOTE_BASE_URL: str = "https://gpu.example.com"
REMOTE_HOST: str = "gpu.example.com"
MODEL_NAME: str = "qwen3.5-4b"
API_KEY: str = "sk-test-secret-key"
RESPONSE_SCHEMA: dict[str, object] = {
    "type": "object",
    "properties": {"cards": {"type": "array"}},
}

# endregion Constants

# region Internal Methods


def _create_request(
    dic_response_schema: dict[str, object] | None = None,
    enm_thinking_mode: EnumModelThinkingMode | None = None,
) -> SmModelInferenceRequest:
    """Build a two-message request with an optional schema and thinking mode."""
    return SmModelInferenceRequest(
        str_model_name=MODEL_NAME,
        lst_sm_messages=[SmModelMessage("system", "s"), SmModelMessage("user", "安妮")],
        dic_response_schema=dic_response_schema,
        flt_temperature=0.2,
        int_max_tokens=160,
        enm_thinking_mode=enm_thinking_mode,
    )


def _create_body(**dic_overrides: object) -> bytes:
    """Build a valid chat completions response body with optional overrides."""
    _dic_body: dict[str, object] = {
        "id": "chatcmpl-1",
        "object": "chat.completion",
        "model": MODEL_NAME,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": '{"cards":[]}'},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 12, "completion_tokens": 3, "total_tokens": 15},
    }
    _dic_body.update(dic_overrides)
    return json.dumps(_dic_body).encode()


def _create_http_error(int_status_code: int, byt_body: bytes) -> HTTPError:
    """Build an HTTPError whose body can be read once."""
    return HTTPError(
        f"{BASE_URL}/v1/chat/completions",
        int_status_code,
        "err",
        Message(),
        io.BytesIO(byt_body),
    )


def _create_src(
    monkeypatch: pytest.MonkeyPatch,
    fake_opener: FakeOpener,
    str_api_key: str | None = None,
) -> SrcOpenAiCompatible:
    """Create a loopback provider whose urllib opener is replaced by the fake."""
    _src_provider: SrcOpenAiCompatible = SrcOpenAiCompatible(
        BASE_URL, str_api_key=str_api_key
    )
    monkeypatch.setattr(_src_provider, "_opener", fake_opener)
    return _src_provider


# endregion Internal Methods

# region Test

# region model_provider


@pytest.mark.unit
def test_model_provider_returns_openai_compatible() -> None:
    """Identify the provider as OpenAiCompatible."""
    _src_provider: SrcOpenAiCompatible = SrcOpenAiCompatible(BASE_URL)

    assert _src_provider.model_provider is EnumModelProvider.OPENAI_COMPATIBLE


# endregion model_provider

# region __init__


@pytest.mark.unit
@pytest.mark.parametrize(
    "str_base_url",
    [
        "http://127.0.0.1:30000",
        "http://localhost:30000/",
        "http://LOCALHOST:30000",
        "http://[::1]:30000",
        "https://127.0.0.1:30000",
    ],
)
def test_init_accepts_loopback_url_without_allowed_hosts(str_base_url: str) -> None:
    """Accept IPv4, IPv6 and named loopback hosts by default."""
    SrcOpenAiCompatible(str_base_url)


@pytest.mark.unit
@pytest.mark.parametrize(
    "set_str_allowed_hosts",
    [None, set(), frozenset(), {" "}],
    ids=["none", "empty_set", "empty_frozenset", "blank_entry"],
)
def test_init_rejects_remote_host_without_allowed_hosts(
    set_str_allowed_hosts: frozenset[str] | set[str] | None,
) -> None:
    """Allow only loopback when no allowed host is configured."""
    with pytest.raises(ValueError):
        SrcOpenAiCompatible(
            REMOTE_BASE_URL, set_str_allowed_hosts=set_str_allowed_hosts
        )


@pytest.mark.unit
@pytest.mark.parametrize(
    "str_base_url",
    [
        "ftp://127.0.0.1",
        "127.0.0.1:30000",
        "http://",
        "http://127.0.0.1:30000?x=1",
        "http://127.0.0.1:30000#frag",
        "http://user:pass@127.0.0.1:30000",
        "http://localhost.evil.com",
        "http://10.0.0.5:30000",
    ],
    ids=[
        "ftp",
        "no_scheme",
        "no_host",
        "query",
        "fragment",
        "credentials",
        "look_alike",
        "private_ip",
    ],
)
def test_init_rejects_invalid_url(str_base_url: str) -> None:
    """Reject non-http, hostless, query, fragment, credential and remote URLs."""
    with pytest.raises(ValueError):
        SrcOpenAiCompatible(str_base_url)


@pytest.mark.unit
@pytest.mark.parametrize(
    "set_str_allowed_hosts",
    [{REMOTE_HOST}, frozenset({"GPU.Example.com"}), {" gpu.example.com "}],
    ids=["set", "mixed_case_frozenset", "padded"],
)
def test_init_accepts_allowed_https_host(
    set_str_allowed_hosts: frozenset[str] | set[str],
) -> None:
    """Match allowed hosts case-insensitively and keep the URL without a slash."""
    _src_provider: SrcOpenAiCompatible = SrcOpenAiCompatible(
        "https://GPU.example.com/", set_str_allowed_hosts=set_str_allowed_hosts
    )

    assert _src_provider.base_url == "https://GPU.example.com"


@pytest.mark.unit
def test_init_rejects_host_outside_allowed_hosts() -> None:
    """Reject a host that is not in the allowed host list."""
    with pytest.raises(ValueError):
        SrcOpenAiCompatible(
            "https://other.example.com", set_str_allowed_hosts={REMOTE_HOST}
        )


@pytest.mark.unit
def test_init_rejects_loopback_outside_allowed_hosts() -> None:
    """Allow only the listed hosts once an allowed host list is configured."""
    with pytest.raises(ValueError):
        SrcOpenAiCompatible(BASE_URL, set_str_allowed_hosts={REMOTE_HOST})


@pytest.mark.unit
def test_init_rejects_insecure_http_for_allowed_remote_host() -> None:
    """Require https for a non-loopback host by default."""
    with pytest.raises(ValueError):
        SrcOpenAiCompatible(
            "http://gpu.example.com", set_str_allowed_hosts={REMOTE_HOST}
        )


@pytest.mark.unit
def test_init_accepts_insecure_http_when_allowed() -> None:
    """Accept a Docker network http URL when insecure http is allowed."""
    _src_provider: SrcOpenAiCompatible = SrcOpenAiCompatible(
        "http://sglang:30000",
        set_str_allowed_hosts={"sglang"},
        bol_allow_insecure_http=True,
    )

    assert _src_provider.base_url == "http://sglang:30000"


@pytest.mark.unit
def test_init_accepts_listed_loopback_over_http() -> None:
    """Accept http for a listed loopback host without the insecure flag."""
    _src_provider: SrcOpenAiCompatible = SrcOpenAiCompatible(
        BASE_URL, set_str_allowed_hosts={"127.0.0.1", REMOTE_HOST}
    )

    assert _src_provider.base_url == BASE_URL


@pytest.mark.unit
@pytest.mark.parametrize("flt_timeout", [0.0, -1.0, float("inf"), float("nan")])
def test_init_rejects_invalid_timeout(flt_timeout: float) -> None:
    """Reject zero, negative and non-finite timeouts."""
    with pytest.raises(ValueError):
        SrcOpenAiCompatible(BASE_URL, flt_timeout=flt_timeout)


# endregion __init__

# region serialize_request


@pytest.mark.unit
def test_serialize_request_builds_non_streaming_chat_body() -> None:
    """Write the model, messages, temperature and max tokens without streaming."""
    _src_provider: SrcOpenAiCompatible = SrcOpenAiCompatible(BASE_URL)

    _dic_body: dict[str, object] = json.loads(
        _src_provider.serialize_request(_create_request())
    )

    assert _dic_body == {
        "model": MODEL_NAME,
        "messages": [
            {"role": "system", "content": "s"},
            {"role": "user", "content": "安妮"},
        ],
        "stream": False,
        "temperature": 0.2,
        "max_tokens": 160,
    }


@pytest.mark.unit
def test_serialize_request_writes_strict_json_schema() -> None:
    """Send the response schema as a strict json_schema response format."""
    _src_provider: SrcOpenAiCompatible = SrcOpenAiCompatible(BASE_URL)

    _dic_body: dict[str, object] = json.loads(
        _src_provider.serialize_request(_create_request(RESPONSE_SCHEMA))
    )

    assert _dic_body["response_format"] == {
        "type": "json_schema",
        "json_schema": {
            "name": "structured_output",
            "strict": True,
            "schema": RESPONSE_SCHEMA,
        },
    }


@pytest.mark.unit
@pytest.mark.parametrize(
    "dic_response_schema", [None, {}], ids=["none", "empty_schema"]
)
def test_serialize_request_omits_response_format_without_schema(
    dic_response_schema: dict[str, object] | None,
) -> None:
    """Leave out response_format when the schema is missing or empty."""
    _src_provider: SrcOpenAiCompatible = SrcOpenAiCompatible(BASE_URL)

    _dic_body: dict[str, object] = json.loads(
        _src_provider.serialize_request(_create_request(dic_response_schema))
    )

    assert "response_format" not in _dic_body


@pytest.mark.unit
@pytest.mark.parametrize(
    ("enm_thinking_mode", "bol_expected"),
    [(EnumModelThinkingMode.DIRECT, False), (EnumModelThinkingMode.THINKING, True)],
    ids=["direct", "thinking"],
)
def test_serialize_request_maps_thinking_mode_to_chat_template_kwargs(
    enm_thinking_mode: EnumModelThinkingMode, bol_expected: bool
) -> None:
    """Send enable_thinking false for Direct and true for Thinking."""
    _src_provider: SrcOpenAiCompatible = SrcOpenAiCompatible(BASE_URL)

    _dic_body: dict[str, object] = json.loads(
        _src_provider.serialize_request(
            _create_request(enm_thinking_mode=enm_thinking_mode)
        )
    )

    assert _dic_body["chat_template_kwargs"] == {"enable_thinking": bol_expected}


@pytest.mark.unit
def test_serialize_request_omits_chat_template_kwargs_without_thinking_mode() -> None:
    """Leave out chat_template_kwargs so the server keeps the model default."""
    _src_provider: SrcOpenAiCompatible = SrcOpenAiCompatible(BASE_URL)

    _dic_body: dict[str, object] = json.loads(
        _src_provider.serialize_request(_create_request())
    )

    assert "chat_template_kwargs" not in _dic_body


@pytest.mark.unit
def test_serialize_request_never_contains_api_key() -> None:
    """Keep the API key out of the serialized request body."""
    _src_provider: SrcOpenAiCompatible = SrcOpenAiCompatible(
        BASE_URL, str_api_key=API_KEY
    )

    _str_request: str = _src_provider.serialize_request(
        _create_request(RESPONSE_SCHEMA, EnumModelThinkingMode.DIRECT)
    )

    assert API_KEY not in _str_request


# endregion serialize_request

# region infer


@pytest.mark.unit
def test_infer_keeps_raw_texts_on_success(monkeypatch: pytest.MonkeyPatch) -> None:
    """Parse the answer and keep the exact request and response bodies."""
    _byt_body: bytes = _create_body()
    _fake_opener: FakeOpener = FakeOpener(byt_body=_byt_body)
    _src_provider: SrcOpenAiCompatible = SrcOpenAiCompatible(
        f"{BASE_URL}/", flt_timeout=3.0
    )
    monkeypatch.setattr(_src_provider, "_opener", _fake_opener)

    _sm_response: SmModelInferenceResponse = asyncio.run(
        _src_provider.infer(_create_request(RESPONSE_SCHEMA))
    )

    assert _sm_response.model_name == MODEL_NAME
    assert _sm_response.content == '{"cards":[]}'
    assert _sm_response.finish_reason == "stop"
    assert _sm_response.prompt_tokens == 12
    assert _sm_response.completion_tokens == 3
    assert _sm_response.model_digest is None
    assert _sm_response.response_content == _byt_body.decode()
    assert _sm_response.request_content == _src_provider.serialize_request(
        _create_request(RESPONSE_SCHEMA)
    )
    _request: Request
    _flt_timeout: float
    _request, _flt_timeout = _fake_opener.requests[0]
    assert _request.full_url == f"{BASE_URL}/v1/chat/completions"
    assert _request.get_method() == "POST"
    assert _request.data == (_sm_response.request_content or "").encode()
    assert _request.get_header("Content-type") == "application/json"
    assert _request.get_header("Authorization") is None
    assert _flt_timeout == 3.0


@pytest.mark.unit
def test_infer_sends_bearer_header_only(monkeypatch: pytest.MonkeyPatch) -> None:
    """Send the stripped API key as a Bearer header and nowhere else."""
    _fake_opener: FakeOpener = FakeOpener(byt_body=_create_body())
    _src_provider: SrcOpenAiCompatible = _create_src(
        monkeypatch, _fake_opener, str_api_key=f"  {API_KEY}  "
    )

    _sm_response: SmModelInferenceResponse = asyncio.run(
        _src_provider.infer(_create_request())
    )

    _request: Request = _fake_opener.requests[0][0]
    assert _request.get_header("Authorization") == f"Bearer {API_KEY}"
    assert API_KEY not in (_sm_response.request_content or "")
    assert API_KEY not in _request.full_url
    assert API_KEY not in repr(_src_provider)


@pytest.mark.unit
@pytest.mark.parametrize(
    "str_api_key", [None, "", "   "], ids=["none", "empty", "blank"]
)
def test_infer_omits_authorization_without_api_key(
    monkeypatch: pytest.MonkeyPatch, str_api_key: str | None
) -> None:
    """Leave out the Authorization header when the key is missing or blank."""
    _fake_opener: FakeOpener = FakeOpener(byt_body=_create_body())
    _src_provider: SrcOpenAiCompatible = _create_src(
        monkeypatch, _fake_opener, str_api_key=str_api_key
    )

    asyncio.run(_src_provider.infer(_create_request()))

    assert _fake_opener.requests[0][0].get_header("Authorization") is None


@pytest.mark.unit
def test_infer_keeps_api_key_out_of_http_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Carry only the server's error body, never the API key."""
    _src_provider: SrcOpenAiCompatible = _create_src(
        monkeypatch,
        FakeOpener(exc_error=_create_http_error(401, b"unauthorized")),
        str_api_key=API_KEY,
    )

    _exception_info: pytest.ExceptionInfo[ModelInferenceError.HttpStatusError]
    with pytest.raises(ModelInferenceError.HttpStatusError) as _exception_info:
        asyncio.run(_src_provider.infer(_create_request()))

    assert _exception_info.value.status_code == 401
    assert _exception_info.value.response_content == "unauthorized"
    assert API_KEY not in str(_exception_info.value)
    assert API_KEY not in repr(_exception_info.value)


@pytest.mark.unit
def test_infer_falls_back_to_request_model_and_skips_bad_counts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Use the request model and None counters when the server omits them."""
    _byt_body: bytes = json.dumps(
        {
            "choices": [{"message": {"content": "free text"}}],
            "usage": {"prompt_tokens": -1, "completion_tokens": True},
        }
    ).encode()
    _src_provider: SrcOpenAiCompatible = _create_src(
        monkeypatch, FakeOpener(byt_body=_byt_body)
    )

    _sm_response: SmModelInferenceResponse = asyncio.run(
        _src_provider.infer(_create_request())
    )

    assert _sm_response.model_name == MODEL_NAME
    assert _sm_response.content == "free text"
    assert _sm_response.finish_reason is None
    assert _sm_response.prompt_tokens is None
    assert _sm_response.completion_tokens is None


@pytest.mark.unit
def test_infer_accepts_missing_usage(monkeypatch: pytest.MonkeyPatch) -> None:
    """Report None counters when the response has no usage object."""
    _src_provider: SrcOpenAiCompatible = _create_src(
        monkeypatch, FakeOpener(byt_body=_create_body(usage=None))
    )

    _sm_response: SmModelInferenceResponse = asyncio.run(
        _src_provider.infer(_create_request())
    )

    assert _sm_response.prompt_tokens is None
    assert _sm_response.completion_tokens is None


@pytest.mark.unit
@pytest.mark.parametrize(
    ("byt_body", "str_reason"),
    [
        (b"nope", "response_not_json"),
        (b"[]", "response_not_object"),
        (b"{}", "choices_missing"),
        (b'{"choices": []}', "choices_missing"),
        (b'{"choices": {"message": {"content": "x"}}}', "choices_missing"),
        (b'{"choices": ["x"]}', "choices_missing"),
        (b'{"choices": [{}]}', "message_content_missing"),
        (b'{"choices": [{"message": "x"}]}', "message_content_missing"),
        (b'{"choices": [{"message": {"content": null}}]}', "message_content_missing"),
        (b'{"choices": [{"message": {"content": 1}}]}', "message_content_missing"),
    ],
    ids=[
        "not_json",
        "not_object",
        "no_choices",
        "empty_choices",
        "choices_not_list",
        "choice_not_object",
        "no_message",
        "message_not_object",
        "null_content",
        "content_not_text",
    ],
)
def test_infer_rejects_invalid_envelope(
    monkeypatch: pytest.MonkeyPatch, byt_body: bytes, str_reason: str
) -> None:
    """Raise ResponseInvalidError with the reason and the raw body."""
    _src_provider: SrcOpenAiCompatible = _create_src(
        monkeypatch, FakeOpener(byt_body=byt_body)
    )

    _exception_info: pytest.ExceptionInfo[ModelInferenceError.ResponseInvalidError]
    with pytest.raises(ModelInferenceError.ResponseInvalidError) as _exception_info:
        asyncio.run(_src_provider.infer(_create_request()))

    assert _exception_info.value.reason == str_reason
    assert _exception_info.value.response_content == byt_body.decode()


@pytest.mark.unit
@pytest.mark.parametrize(
    ("exc_error", "typ_expected"),
    [
        (_create_http_error(500, b"oops"), ModelInferenceError.HttpStatusError),
        (TimeoutError(), ModelInferenceError.RequestTimeoutError),
        (URLError(TimeoutError()), ModelInferenceError.RequestTimeoutError),
        (URLError("refused"), ModelInferenceError.ProviderUnavailableError),
        (ConnectionResetError(), ModelInferenceError.ProviderUnavailableError),
    ],
    ids=["http_error", "timeout", "url_timeout", "url_refused", "connection_reset"],
)
def test_infer_maps_transport_error(
    monkeypatch: pytest.MonkeyPatch,
    exc_error: BaseException,
    typ_expected: type[ModelInferenceError.ProviderError],
) -> None:
    """Translate urllib and socket failures into provider errors."""
    _src_provider: SrcOpenAiCompatible = _create_src(
        monkeypatch, FakeOpener(exc_error=exc_error)
    )

    with pytest.raises(typ_expected):
        asyncio.run(_src_provider.infer(_create_request()))


@pytest.mark.unit
def test_infer_keeps_http_status_and_body(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the HTTP status code and the error body on HttpStatusError."""
    _src_provider: SrcOpenAiCompatible = _create_src(
        monkeypatch, FakeOpener(exc_error=_create_http_error(503, b"busy"))
    )

    _exception_info: pytest.ExceptionInfo[ModelInferenceError.HttpStatusError]
    with pytest.raises(ModelInferenceError.HttpStatusError) as _exception_info:
        asyncio.run(_src_provider.infer(_create_request()))

    assert _exception_info.value.status_code == 503
    assert _exception_info.value.response_content == "busy"


@pytest.mark.unit
def test_infer_rejects_oversized_response(monkeypatch: pytest.MonkeyPatch) -> None:
    """Reject a body larger than INT_MAX_RESPONSE_BYTES."""
    _src_provider: SrcOpenAiCompatible = _create_src(
        monkeypatch,
        FakeOpener(byt_body=b"x" * (SrcOpenAiCompatible.INT_MAX_RESPONSE_BYTES + 1)),
    )

    _exception_info: pytest.ExceptionInfo[ModelInferenceError.ResponseInvalidError]
    with pytest.raises(ModelInferenceError.ResponseInvalidError) as _exception_info:
        asyncio.run(_src_provider.infer(_create_request()))

    assert _exception_info.value.reason == "response_too_large"


@pytest.mark.unit
def test_infer_accepts_response_at_size_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    """Read a body of exactly INT_MAX_RESPONSE_BYTES before parsing it."""
    _byt_body: bytes = _create_body()
    _byt_padded: bytes = _byt_body + b" " * (
        SrcOpenAiCompatible.INT_MAX_RESPONSE_BYTES - len(_byt_body)
    )
    _src_provider: SrcOpenAiCompatible = _create_src(
        monkeypatch, FakeOpener(byt_body=_byt_padded)
    )

    _sm_response: SmModelInferenceResponse = asyncio.run(
        _src_provider.infer(_create_request())
    )

    assert _sm_response.content == '{"cards":[]}'


# endregion infer

# region _RejectRedirectHandler


@pytest.mark.unit
def test_reject_redirect_handler_refuses_redirect() -> None:
    """Raise ProviderUnavailableError instead of following a redirect."""
    _redirect_handler: HTTPRedirectHandler = (
        SrcOpenAiCompatible._RejectRedirectHandler()
    )
    _request: Request = Request(f"{BASE_URL}/v1/chat/completions", method="POST")

    with pytest.raises(ModelInferenceError.ProviderUnavailableError):
        _redirect_handler.redirect_request(
            _request, None, 307, "redirect", Message(), "https://evil.example.com"
        )


@pytest.mark.unit
def test_init_installs_reject_redirect_handler() -> None:
    """Build the opener with the redirect-refusing handler."""
    _src_provider: SrcOpenAiCompatible = SrcOpenAiCompatible(BASE_URL)

    _obj_handler: object
    assert any(
        isinstance(_obj_handler, SrcOpenAiCompatible._RejectRedirectHandler)
        for _obj_handler in _src_provider._opener.handlers
    )


# endregion _RejectRedirectHandler

# endregion Test
