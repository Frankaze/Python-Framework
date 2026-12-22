"""Call a local Ollama server through its native chat API."""

import asyncio
import json
from http.client import HTTPResponse
from ipaddress import ip_address
from math import isfinite
from urllib.error import HTTPError, URLError
from urllib.parse import SplitResult, urlsplit
from urllib.request import (
    HTTPRedirectHandler,
    OpenerDirector,
    Request,
    build_opener,
)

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
from framework_source.intelligence.providers.source_model_provider_base import (
    SourceModelProviderBase,
)


class SrcOllama(SourceModelProviderBase):
    """Send non-streaming chat requests to Ollama POST /api/chat.

    By default only loopback hosts are accepted, so user data never leaves
    the machine; bol_loopback_only=False also accepts any other http(s) host,
    such as an Ollama container on a private network. HTTP redirects are
    always refused instead of followed. The thinking mode maps
    to the native "think" flag, which is left out when no mode is set, and the
    output schema goes to the native "format" field.
    """

    # region Constants

    STR_CHAT_PATH: str = "/api/chat"
    SET_STR_LOOPBACK_HOSTS: frozenset[str] = frozenset({"localhost"})
    INT_MAX_RESPONSE_BYTES: int = 1_048_576

    # endregion Constants

    # region Properties

    @property
    def model_provider(self) -> EnumModelProvider:
        return EnumModelProvider.OLLAMA

    @property
    def base_url(self) -> str:
        return self._str_base_url

    @property
    def loopback_only(self) -> bool:
        return self._bol_loopback_only

    # endregion Properties

    # region Constructor & Special Methods

    def __init__(
        self,
        str_base_url: str,
        flt_timeout: float = 10.0,
        int_num_ctx: int | None = None,
        *,
        bol_loopback_only: bool = True,
    ) -> None:
        if int_num_ctx is not None and (
            isinstance(int_num_ctx, bool) or int_num_ctx <= 0
        ):
            raise ValueError("int_num_ctx must be positive")
        self._int_num_ctx: int | None = int_num_ctx
        if not isfinite(flt_timeout) or flt_timeout <= 0:
            raise ValueError("Ollama timeout must be a positive finite number.")
        super().__init__(flt_timeout)
        self._bol_loopback_only: bool = bol_loopback_only
        self._str_base_url: str = self._validate_base_url(str_base_url)
        self._opener: OpenerDirector = build_opener(SrcOllama._RejectRedirectHandler)

    # endregion Constructor & Special Methods

    # region Public Methods

    def serialize_request(self, sm_request: SmModelInferenceRequest) -> str:
        """Return the exact JSON body sent to /api/chat."""
        _sm_message: SmModelMessage
        _dic_options: dict[str, float | int] = {
            "temperature": sm_request.temperature,
            "num_predict": sm_request.max_tokens,
        }
        if self._int_num_ctx is not None:
            _dic_options["num_ctx"] = self._int_num_ctx
        _dic_body: dict[str, object] = {
            "model": sm_request.model_name,
            "messages": [
                {"role": _sm_message.role, "content": _sm_message.content}
                for _sm_message in sm_request.messages
            ],
            "stream": False,
            "options": _dic_options,
        }
        if sm_request.thinking_mode is not None:
            _dic_body["think"] = (
                sm_request.thinking_mode is EnumModelThinkingMode.THINKING
            )
        if sm_request.response_schema is not None:
            _dic_body["format"] = sm_request.response_schema
        return json.dumps(_dic_body, ensure_ascii=False, separators=(",", ":"))

    async def infer(
        self, sm_request: SmModelInferenceRequest
    ) -> SmModelInferenceResponse:
        """Post the chat request on a worker thread and parse the answer."""
        _str_request: str = self.serialize_request(sm_request)
        _str_response: str = await asyncio.to_thread(self._post_chat, _str_request)
        return self._parse_response(sm_request, _str_request, _str_response)

    # endregion Public Methods

    # region Internal Methods

    def _validate_base_url(self, str_base_url: str) -> str:
        """Accept http(s) URLs; require a loopback host unless disabled."""
        _splr_url: SplitResult = urlsplit(str_base_url.strip())
        if _splr_url.scheme not in ("http", "https") or not _splr_url.hostname:
            raise ValueError("Ollama base URL must be an http(s) URL with a host.")
        if self._bol_loopback_only and not self._is_loopback_host(_splr_url.hostname):
            raise ValueError("Ollama base URL must point to a loopback host.")
        if _splr_url.query or _splr_url.fragment:
            raise ValueError("Ollama base URL must not contain a query or fragment.")
        return f"{_splr_url.scheme}://{_splr_url.netloc}{_splr_url.path.rstrip('/')}"

    @classmethod
    def _is_loopback_host(cls, str_host: str) -> bool:
        """Return True for localhost or a loopback IP literal."""
        if str_host.lower() in cls.SET_STR_LOOPBACK_HOSTS:
            return True
        try:
            return ip_address(str_host).is_loopback
        except ValueError:
            return False

    def _post_chat(self, str_request: str) -> str:
        """POST the body and return the response text; raise structured errors."""
        _req: Request = Request(
            f"{self._str_base_url}{self.STR_CHAT_PATH}",
            data=str_request.encode("utf-8"),
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            method="POST",
        )
        try:
            _resp: HTTPResponse
            with self._opener.open(_req, timeout=self.timeout) as _resp:
                return self._read_text(_resp)
        except HTTPError as _exc_http:
            _str_body: str | None = None
            try:
                _str_body = _exc_http.read(self.INT_MAX_RESPONSE_BYTES).decode(
                    "utf-8", errors="replace"
                )
            except OSError:
                _str_body = None
            raise ModelInferenceError.HttpStatusError(
                _exc_http.code, _str_body
            ) from _exc_http
        except TimeoutError as _exc_timeout:
            raise ModelInferenceError.RequestTimeoutError() from _exc_timeout
        except URLError as _exc_url:
            if isinstance(_exc_url.reason, TimeoutError):
                raise ModelInferenceError.RequestTimeoutError() from _exc_url
            raise ModelInferenceError.ProviderUnavailableError() from _exc_url
        except OSError as _exc_os:
            raise ModelInferenceError.ProviderUnavailableError() from _exc_os

    def _read_text(self, resp: HTTPResponse) -> str:
        """Read a bounded UTF-8 response body."""
        _byt_body: bytes = resp.read(self.INT_MAX_RESPONSE_BYTES + 1)
        _str_body: str = _byt_body[: self.INT_MAX_RESPONSE_BYTES].decode(
            "utf-8", errors="replace"
        )
        if len(_byt_body) > self.INT_MAX_RESPONSE_BYTES:
            raise ModelInferenceError.ResponseInvalidError(
                "response_too_large", _str_body
            )
        return _str_body

    @staticmethod
    def _parse_response(
        sm_request: SmModelInferenceRequest, str_request: str, str_response: str
    ) -> SmModelInferenceResponse:
        """Validate the Ollama envelope and map it to the neutral response."""
        try:
            _obj_body: object = json.loads(str_response)
        except ValueError as _exc_error:
            raise ModelInferenceError.ResponseInvalidError(
                "response_not_json", str_response
            ) from _exc_error
        if not isinstance(_obj_body, dict):
            raise ModelInferenceError.ResponseInvalidError(
                "response_not_object", str_response
            )
        if _obj_body.get("done") is not True:
            raise ModelInferenceError.ResponseInvalidError(
                "response_not_done", str_response
            )
        _obj_message: object = _obj_body.get("message")
        if not isinstance(_obj_message, dict) or not isinstance(
            _obj_message.get("content"), str
        ):
            raise ModelInferenceError.ResponseInvalidError(
                "message_content_missing", str_response
            )
        _obj_model: object = _obj_body.get("model")
        _obj_done_reason: object = _obj_body.get("done_reason")
        return SmModelInferenceResponse(
            str_model_name=(
                _obj_model if isinstance(_obj_model, str) else sm_request.model_name
            ),
            str_model_digest=None,
            str_content=_obj_message["content"],
            str_finish_reason=(
                _obj_done_reason if isinstance(_obj_done_reason, str) else None
            ),
            int_prompt_tokens=SrcOllama._read_count(_obj_body, "prompt_eval_count"),
            int_completion_tokens=SrcOllama._read_count(_obj_body, "eval_count"),
            str_request_content=str_request,
            str_response_content=str_response,
        )

    @staticmethod
    def _read_count(dic_body: dict[str, object], str_key: str) -> int | None:
        """Return a non-negative integer counter or None."""
        _obj_value: object = dic_body.get(str_key)
        if isinstance(_obj_value, bool) or not isinstance(_obj_value, int):
            return None
        return _obj_value if _obj_value >= 0 else None

    # endregion Internal Methods

    # region Nested Classes

    class _RejectRedirectHandler(HTTPRedirectHandler):
        """Refuse every HTTP redirect instead of following it."""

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
            raise ModelInferenceError.ProviderUnavailableError()

        # endregion Public Methods

    # endregion Nested Classes
