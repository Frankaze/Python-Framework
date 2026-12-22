"""Call an OpenAI-compatible server through its chat completions API."""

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


class SrcOpenAiCompatible(SourceModelProviderBase):
    """Send non-streaming chat requests to POST /v1/chat/completions.

    Works with SGLang, vLLM, llama-server and other servers speaking the
    OpenAI chat completions protocol. Without an allowed-host list only
    loopback hosts are accepted; with one, only the listed hosts are, and
    non-loopback hosts must use https unless insecure http is explicitly
    allowed (e.g. a Docker network service). HTTP redirects are refused.
    The API key travels only in the Authorization header and never appears
    in the serialized request or in errors.
    """

    # region Constants

    STR_CHAT_PATH: str = "/v1/chat/completions"
    STR_SCHEMA_NAME: str = "structured_output"
    SET_STR_LOOPBACK_HOSTS: frozenset[str] = frozenset({"localhost"})
    INT_MAX_RESPONSE_BYTES: int = 1_048_576

    # endregion Constants

    # region Properties

    @property
    def model_provider(self) -> EnumModelProvider:
        return EnumModelProvider.OPENAI_COMPATIBLE

    @property
    def base_url(self) -> str:
        return self._str_base_url

    # endregion Properties

    # region Constructor & Special Methods

    def __init__(
        self,
        str_base_url: str,
        flt_timeout: float = 10.0,
        *,
        str_api_key: str | None = None,
        set_str_allowed_hosts: frozenset[str] | set[str] | None = None,
        bol_allow_insecure_http: bool = False,
    ) -> None:
        if not isfinite(flt_timeout) or flt_timeout <= 0:
            raise ValueError(
                "OpenAI-compatible timeout must be a positive finite number."
            )
        super().__init__(flt_timeout)
        _str_host: str
        self._set_str_allowed_hosts: frozenset[str] = frozenset(
            _str_host.strip().lower()
            for _str_host in (set_str_allowed_hosts or ())
            if _str_host.strip()
        )
        self._bol_allow_insecure_http: bool = bol_allow_insecure_http
        self._str_base_url: str = self._validate_base_url(str_base_url)
        _str_api_key: str = (str_api_key or "").strip()
        self._str_api_key: str | None = _str_api_key or None
        self._opener: OpenerDirector = build_opener(
            SrcOpenAiCompatible._RejectRedirectHandler
        )

    # endregion Constructor & Special Methods

    # region Public Methods

    def serialize_request(self, sm_request: SmModelInferenceRequest) -> str:
        """Return the exact JSON body sent to /v1/chat/completions."""
        _sm_message: SmModelMessage
        _dic_body: dict[str, object] = {
            "model": sm_request.model_name,
            "messages": [
                {"role": _sm_message.role, "content": _sm_message.content}
                for _sm_message in sm_request.messages
            ],
            "stream": False,
            "temperature": sm_request.temperature,
            "max_tokens": sm_request.max_tokens,
        }
        if sm_request.response_schema:
            _dic_body["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": self.STR_SCHEMA_NAME,
                    "strict": True,
                    "schema": sm_request.response_schema,
                },
            }
        if sm_request.thinking_mode is not None:
            _dic_body["chat_template_kwargs"] = {
                "enable_thinking": (
                    sm_request.thinking_mode is EnumModelThinkingMode.THINKING
                )
            }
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
        """Accept only http(s) URLs to an allowed host without query or fragment."""
        _splr_url: SplitResult = urlsplit(str_base_url.strip())
        if _splr_url.scheme not in ("http", "https") or not _splr_url.hostname:
            raise ValueError(
                "OpenAI-compatible base URL must be an http(s) URL with a host."
            )
        if _splr_url.query or _splr_url.fragment:
            raise ValueError(
                "OpenAI-compatible base URL must not contain a query or fragment."
            )
        if _splr_url.username is not None or _splr_url.password is not None:
            raise ValueError(
                "OpenAI-compatible base URL must not contain user credentials."
            )
        _str_host: str = _splr_url.hostname.lower()
        _bol_is_loopback: bool = self._is_loopback_host(_str_host)
        if not self._set_str_allowed_hosts:
            if not _bol_is_loopback:
                raise ValueError(
                    "OpenAI-compatible base URL must point to a loopback host "
                    "when no allowed hosts are configured."
                )
        elif _str_host not in self._set_str_allowed_hosts:
            raise ValueError(
                "OpenAI-compatible base URL host is not in the allowed hosts."
            )
        if (
            not _bol_is_loopback
            and _splr_url.scheme != "https"
            and not self._bol_allow_insecure_http
        ):
            raise ValueError(
                "OpenAI-compatible base URL must use https for a non-loopback host."
            )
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
        _dic_headers: dict[str, str] = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if self._str_api_key is not None:
            _dic_headers["Authorization"] = f"Bearer {self._str_api_key}"
        _req: Request = Request(
            f"{self._str_base_url}{self.STR_CHAT_PATH}",
            data=str_request.encode("utf-8"),
            headers=_dic_headers,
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
        """Validate the chat completions envelope and map it to the neutral response."""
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
        _obj_choices: object = _obj_body.get("choices")
        if not isinstance(_obj_choices, list) or not _obj_choices:
            raise ModelInferenceError.ResponseInvalidError(
                "choices_missing", str_response
            )
        _obj_choice: object = _obj_choices[0]
        if not isinstance(_obj_choice, dict):
            raise ModelInferenceError.ResponseInvalidError(
                "choices_missing", str_response
            )
        _obj_message: object = _obj_choice.get("message")
        if not isinstance(_obj_message, dict) or not isinstance(
            _obj_message.get("content"), str
        ):
            raise ModelInferenceError.ResponseInvalidError(
                "message_content_missing", str_response
            )
        _obj_model: object = _obj_body.get("model")
        _obj_finish_reason: object = _obj_choice.get("finish_reason")
        _obj_usage: object = _obj_body.get("usage")
        _dic_usage: dict[str, object] = (
            _obj_usage if isinstance(_obj_usage, dict) else {}
        )
        return SmModelInferenceResponse(
            str_model_name=(
                _obj_model if isinstance(_obj_model, str) else sm_request.model_name
            ),
            str_model_digest=None,
            str_content=_obj_message["content"],
            str_finish_reason=(
                _obj_finish_reason if isinstance(_obj_finish_reason, str) else None
            ),
            int_prompt_tokens=SrcOpenAiCompatible._read_count(
                _dic_usage, "prompt_tokens"
            ),
            int_completion_tokens=SrcOpenAiCompatible._read_count(
                _dic_usage, "completion_tokens"
            ),
            str_request_content=str_request,
            str_response_content=str_response,
        )

    @staticmethod
    def _read_count(dic_usage: dict[str, object], str_key: str) -> int | None:
        """Return a non-negative integer counter or None."""
        _obj_value: object = dic_usage.get(str_key)
        if isinstance(_obj_value, bool) or not isinstance(_obj_value, int):
            return None
        return _obj_value if _obj_value >= 0 else None

    # endregion Internal Methods

    # region Nested Classes

    class _RejectRedirectHandler(HTTPRedirectHandler):
        """Refuse every HTTP redirect so the API key never follows one."""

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
