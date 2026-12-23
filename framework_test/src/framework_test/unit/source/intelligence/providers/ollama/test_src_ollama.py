"""Offline unit tests for the Ollama model provider; no network is used."""

import asyncio
import io
import json
from email.message import Message
from urllib.error import HTTPError, URLError
from urllib.request import Request

import pytest

from framework_common.enums.enum_model_thinking_mode import EnumModelThinkingMode
from framework_common.errors.containers.model_inference_error import (
    ModelInferenceError,
)
from framework_source.intelligence.models.sm_model_inference import (
    SmModelInferenceRequest,
    SmModelInferenceResponse,
    SmModelMessage,
)
from framework_source.intelligence.providers.ollama.src_ollama import SrcOllama
from framework_test.support.fakes.source.fake_url_opener import FakeOpener

# region Constants

BASE_URL: str = "http://127.0.0.1:11434"
MODEL_NAME: str = "qwen3:8b"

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
        flt_temperature=0.0,
        int_max_tokens=160,
        enm_thinking_mode=enm_thinking_mode,
    )


def _create_http_error(int_status_code: int, byt_body: bytes) -> HTTPError:
    """Build an HTTPError whose body can be read once."""
    return HTTPError(
        f"{BASE_URL}/api/chat", int_status_code, "err", Message(), io.BytesIO(byt_body)
    )


def _create_src(monkeypatch: pytest.MonkeyPatch, fake_opener: FakeOpener) -> SrcOllama:
    """Create a provider whose urllib opener is replaced by the fake."""
    _src_ollama: SrcOllama = SrcOllama(BASE_URL)
    monkeypatch.setattr(_src_ollama, "_opener", fake_opener)
    return _src_ollama


# endregion Internal Methods

# region Test

# region __init__


@pytest.mark.unit
@pytest.mark.parametrize(
    "str_base_url",
    ["http://127.0.0.1:11434", "http://localhost:11434/", "http://[::1]:11434"],
)
def test_init_accepts_loopback_url(str_base_url: str) -> None:
    """Accept IPv4, IPv6 and named loopback hosts."""
    SrcOllama(str_base_url)


@pytest.mark.unit
@pytest.mark.parametrize(
    "str_base_url",
    [
        "http://10.0.0.5:11434",
        "https://ollama.com",
        "ftp://127.0.0.1",
        "http://127.0.0.1:11434?x=1",
        "http://localhost.evil.com",
    ],
)
def test_init_rejects_non_loopback_url(str_base_url: str) -> None:
    """Reject private, public, non-http, query and look-alike hosts."""
    with pytest.raises(ValueError):
        SrcOllama(str_base_url)


@pytest.mark.unit
def test_init_defaults_to_loopback_only() -> None:
    """Keep the loopback-only boundary when the option is not given."""
    assert SrcOllama(BASE_URL).is_loopback_only is True


@pytest.mark.unit
@pytest.mark.parametrize(
    ("str_base_url", "str_expected_url"),
    [
        ("http://10.0.0.5:11434", "http://10.0.0.5:11434"),
        ("http://ollama:11434/", "http://ollama:11434"),
        ("https://ollama.example.com/base/", "https://ollama.example.com/base"),
        ("http://127.0.0.1:11434", "http://127.0.0.1:11434"),
    ],
)
def test_init_accepts_any_host_when_not_loopback_only(
    str_base_url: str, str_expected_url: str
) -> None:
    """Accept private, named and public http(s) hosts once loopback is lifted."""
    _src_ollama: SrcOllama = SrcOllama(str_base_url, bol_is_loopback_only=False)

    assert _src_ollama.is_loopback_only is False
    assert _src_ollama.base_url == str_expected_url


@pytest.mark.unit
@pytest.mark.parametrize(
    "str_base_url",
    [
        "ftp://10.0.0.5",
        "http://10.0.0.5:11434?x=1",
        "http://10.0.0.5:11434#frag",
        "http://",
        "ollama:11434",
    ],
)
def test_init_still_rejects_invalid_url_when_not_loopback_only(
    str_base_url: str,
) -> None:
    """Keep scheme, host, query and fragment checks without the loopback rule."""
    with pytest.raises(ValueError):
        SrcOllama(str_base_url, bol_is_loopback_only=False)


@pytest.mark.unit
def test_infer_posts_to_remote_host_when_not_loopback_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Send the chat request to the configured non-loopback base URL."""
    _fake_opener: FakeOpener = FakeOpener(
        byt_body=json.dumps(
            {"model": MODEL_NAME, "done": True, "message": {"content": "{}"}}
        ).encode("utf-8")
    )
    _src_ollama: SrcOllama = SrcOllama(
        "http://ollama:11434", bol_is_loopback_only=False
    )
    monkeypatch.setattr(_src_ollama, "_opener", _fake_opener)

    asyncio.run(_src_ollama.infer(_create_request()))

    _req: Request = _fake_opener.requests[0][0]
    assert _req.full_url == "http://ollama:11434/api/chat"


@pytest.mark.unit
def test_init_rejects_non_positive_timeout() -> None:
    """Reject a zero timeout."""
    with pytest.raises(ValueError):
        SrcOllama(BASE_URL, flt_timeout=0)


@pytest.mark.unit
@pytest.mark.parametrize("int_num_ctx", [0, -1, True, False])
def test_init_rejects_invalid_context_size(int_num_ctx: int) -> None:
    """Reject nonpositive and boolean context sizes."""
    with pytest.raises(ValueError, match="int_num_ctx"):
        SrcOllama(BASE_URL, int_num_ctx=int_num_ctx)


# endregion __init__

# region serialize_request


@pytest.mark.unit
def test_serialize_request_builds_non_streaming_chat_body() -> None:
    """Write the model, options, schema and messages without streaming."""
    _src_ollama: SrcOllama = SrcOllama(BASE_URL)

    _dic_body: dict[str, object] = json.loads(
        _src_ollama.serialize_request(_create_request({"type": "object"}))
    )

    assert _dic_body["model"] == MODEL_NAME
    assert _dic_body["stream"] is False
    assert _dic_body["options"] == {"temperature": 0.0, "num_predict": 160}
    assert _dic_body["format"] == {"type": "object"}
    _obj_messages: object = _dic_body["messages"]
    assert isinstance(_obj_messages, list)
    assert _obj_messages[1] == {"role": "user", "content": "安妮"}


@pytest.mark.unit
def test_serialize_request_omits_format_without_schema() -> None:
    """Leave out format when the request has no response schema."""
    _src_ollama: SrcOllama = SrcOllama(BASE_URL)

    _dic_body: dict[str, object] = json.loads(
        _src_ollama.serialize_request(_create_request())
    )

    assert "format" not in _dic_body


@pytest.mark.unit
@pytest.mark.parametrize(
    ("enm_thinking_mode", "bol_expected"),
    [(EnumModelThinkingMode.DIRECT, False), (EnumModelThinkingMode.THINKING, True)],
    ids=["direct", "thinking"],
)
def test_serialize_request_maps_thinking_mode_to_think(
    enm_thinking_mode: EnumModelThinkingMode, bol_expected: bool
) -> None:
    """Send think false for Direct and true for Thinking."""
    _src_ollama: SrcOllama = SrcOllama(BASE_URL)

    _dic_body: dict[str, object] = json.loads(
        _src_ollama.serialize_request(
            _create_request(enm_thinking_mode=enm_thinking_mode)
        )
    )

    assert _dic_body["think"] is bol_expected


@pytest.mark.unit
def test_serialize_request_omits_think_without_thinking_mode() -> None:
    """Leave out think so Ollama keeps the model default when no mode is set."""
    _src_ollama: SrcOllama = SrcOllama(BASE_URL)

    _dic_body: dict[str, object] = json.loads(
        _src_ollama.serialize_request(_create_request())
    )

    assert "think" not in _dic_body


@pytest.mark.unit
def test_serialize_request_includes_configured_context_size() -> None:
    """Keep context size independent of the output budget."""
    _src_ollama: SrcOllama = SrcOllama(BASE_URL, int_num_ctx=8192)
    _dic_body: dict[str, object] = json.loads(
        _src_ollama.serialize_request(_create_request())
    )
    assert _dic_body["options"] == {
        "temperature": 0.0,
        "num_predict": 160,
        "num_ctx": 8192,
    }


# endregion serialize_request

# region infer


@pytest.mark.unit
def test_infer_keeps_raw_texts_on_success(monkeypatch: pytest.MonkeyPatch) -> None:
    """Parse the answer and keep the exact request and response bodies."""
    _str_body: str = json.dumps(
        {
            "model": MODEL_NAME,
            "message": {"role": "assistant", "content": '{"cards":[]}'},
            "done": True,
            "done_reason": "stop",
            "prompt_eval_count": 12,
            "eval_count": 3,
        }
    )
    _fake_opener: FakeOpener = FakeOpener(byt_body=_str_body.encode())
    _src_ollama: SrcOllama = SrcOllama(f"{BASE_URL}/", flt_timeout=3.0)
    monkeypatch.setattr(_src_ollama, "_opener", _fake_opener)

    _sm_response: SmModelInferenceResponse = asyncio.run(
        _src_ollama.infer(_create_request())
    )

    assert _sm_response.content == '{"cards":[]}'
    assert _sm_response.finish_reason == "stop"
    assert _sm_response.prompt_tokens == 12
    assert _sm_response.completion_tokens == 3
    assert _sm_response.model_digest is None
    assert _sm_response.response_content == _str_body
    assert _sm_response.request_content == _src_ollama.serialize_request(
        _create_request()
    )
    _req: Request
    _flt_timeout: float
    _req, _flt_timeout = _fake_opener.requests[0]
    assert _req.full_url == f"{BASE_URL}/api/chat"
    assert _flt_timeout == 3.0


@pytest.mark.unit
@pytest.mark.parametrize(
    ("byt_body", "str_reason"),
    [
        (b"nope", "response_not_json"),
        (b"[]", "response_not_object"),
        (b'{"done": false, "message": {"content": "x"}}', "response_not_done"),
        (b'{"done": true, "message": {}}', "message_content_missing"),
    ],
)
def test_infer_rejects_invalid_envelope(
    monkeypatch: pytest.MonkeyPatch, byt_body: bytes, str_reason: str
) -> None:
    """Raise ResponseInvalidError with the reason and the raw body."""
    _src_ollama: SrcOllama = _create_src(monkeypatch, FakeOpener(byt_body=byt_body))

    _exception_info: pytest.ExceptionInfo[ModelInferenceError.ResponseInvalidError]
    with pytest.raises(ModelInferenceError.ResponseInvalidError) as _exception_info:
        asyncio.run(_src_ollama.infer(_create_request()))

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
    _src_ollama: SrcOllama = _create_src(monkeypatch, FakeOpener(exc_error=exc_error))

    with pytest.raises(typ_expected):
        asyncio.run(_src_ollama.infer(_create_request()))


@pytest.mark.unit
def test_infer_keeps_http_status_and_body(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the HTTP status code and the error body on HttpStatusError."""
    _src_ollama: SrcOllama = _create_src(
        monkeypatch, FakeOpener(exc_error=_create_http_error(503, b"busy"))
    )

    _exception_info: pytest.ExceptionInfo[ModelInferenceError.HttpStatusError]
    with pytest.raises(ModelInferenceError.HttpStatusError) as _exception_info:
        asyncio.run(_src_ollama.infer(_create_request()))

    assert _exception_info.value.status_code == 503
    assert _exception_info.value.response_content == "busy"


@pytest.mark.unit
def test_infer_rejects_oversized_response(monkeypatch: pytest.MonkeyPatch) -> None:
    """Reject a body larger than MAX_RESPONSE_BYTES."""
    _src_ollama: SrcOllama = _create_src(
        monkeypatch,
        FakeOpener(byt_body=b"x" * (SrcOllama.MAX_RESPONSE_BYTES + 1)),
    )

    _exception_info: pytest.ExceptionInfo[ModelInferenceError.ResponseInvalidError]
    with pytest.raises(ModelInferenceError.ResponseInvalidError) as _exception_info:
        asyncio.run(_src_ollama.infer(_create_request()))

    assert _exception_info.value.reason == "response_too_large"


# endregion infer

# endregion Test
