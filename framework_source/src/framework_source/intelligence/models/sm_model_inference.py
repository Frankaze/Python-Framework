"""Provider-neutral messages, requests and responses for one model inference."""

from framework_common.enums.enum_model_thinking_mode import EnumModelThinkingMode


class SmModelMessage:
    """Hold one chat message sent to a model."""

    # region Properties

    @property
    def role(self) -> str:
        return self._str_role

    @role.setter
    def role(self, str_role: str) -> None:
        self._str_role = str_role

    @property
    def content(self) -> str:
        return self._str_content

    @content.setter
    def content(self, str_content: str) -> None:
        self._str_content = str_content

    # endregion Properties

    # region Constructor & Special Methods

    def __init__(self, str_role: str, str_content: str) -> None:
        self._str_role: str = str_role
        self._str_content: str = str_content

    # endregion Constructor & Special Methods


class SmModelInferenceRequest:
    """Describe one non-streaming chat inference independent of any protocol.

    response_schema is a JSON Schema the provider should enforce on the
    output; None asks for free text. thinking_mode asks the model to answer
    directly or to think first; None leaves the model's own default.
    """

    # region Properties

    @property
    def model_name(self) -> str:
        return self._str_model_name

    @model_name.setter
    def model_name(self, str_model_name: str) -> None:
        self._str_model_name = str_model_name

    @property
    def messages(self) -> list[SmModelMessage]:
        return self._lst_sm_messages

    @messages.setter
    def messages(self, lst_sm_messages: list[SmModelMessage]) -> None:
        self._lst_sm_messages = lst_sm_messages

    @property
    def response_schema(self) -> dict[str, object] | None:
        return self._dic_response_schema

    @response_schema.setter
    def response_schema(self, dic_response_schema: dict[str, object] | None) -> None:
        self._dic_response_schema = dic_response_schema

    @property
    def temperature(self) -> float:
        return self._flt_temperature

    @temperature.setter
    def temperature(self, flt_temperature: float) -> None:
        self._flt_temperature = flt_temperature

    @property
    def max_tokens(self) -> int:
        return self._int_max_tokens

    @max_tokens.setter
    def max_tokens(self, int_max_tokens: int) -> None:
        self._int_max_tokens = int_max_tokens

    @property
    def thinking_mode(self) -> EnumModelThinkingMode | None:
        return self._enm_thinking_mode

    @thinking_mode.setter
    def thinking_mode(self, enm_thinking_mode: EnumModelThinkingMode | None) -> None:
        self._enm_thinking_mode = enm_thinking_mode

    # endregion Properties

    # region Constructor & Special Methods

    def __init__(
        self,
        str_model_name: str,
        lst_sm_messages: list[SmModelMessage],
        dic_response_schema: dict[str, object] | None,
        flt_temperature: float,
        int_max_tokens: int,
        enm_thinking_mode: EnumModelThinkingMode | None = None,
    ) -> None:
        self._str_model_name: str = str_model_name
        self._lst_sm_messages: list[SmModelMessage] = lst_sm_messages
        self._dic_response_schema: dict[str, object] | None = dic_response_schema
        self._flt_temperature: float = flt_temperature
        self._int_max_tokens: int = int_max_tokens
        self._enm_thinking_mode: EnumModelThinkingMode | None = enm_thinking_mode

    # endregion Constructor & Special Methods


class SmModelInferenceResponse:
    """Carry a model's answer and the exact raw request and response texts.

    Fields the provider did not report stay None.
    """

    # region Properties

    @property
    def model_name(self) -> str:
        return self._str_model_name

    @model_name.setter
    def model_name(self, str_model_name: str) -> None:
        self._str_model_name = str_model_name

    @property
    def model_digest(self) -> str | None:
        return self._str_model_digest

    @model_digest.setter
    def model_digest(self, str_model_digest: str | None) -> None:
        self._str_model_digest = str_model_digest

    @property
    def content(self) -> str | None:
        return self._str_content

    @content.setter
    def content(self, str_content: str | None) -> None:
        self._str_content = str_content

    @property
    def finish_reason(self) -> str | None:
        return self._str_finish_reason

    @finish_reason.setter
    def finish_reason(self, str_finish_reason: str | None) -> None:
        self._str_finish_reason = str_finish_reason

    @property
    def prompt_tokens(self) -> int | None:
        return self._int_prompt_tokens

    @prompt_tokens.setter
    def prompt_tokens(self, int_prompt_tokens: int | None) -> None:
        self._int_prompt_tokens = int_prompt_tokens

    @property
    def completion_tokens(self) -> int | None:
        return self._int_completion_tokens

    @completion_tokens.setter
    def completion_tokens(self, int_completion_tokens: int | None) -> None:
        self._int_completion_tokens = int_completion_tokens

    @property
    def request_content(self) -> str | None:
        return self._str_request_content

    @request_content.setter
    def request_content(self, str_request_content: str | None) -> None:
        self._str_request_content = str_request_content

    @property
    def response_content(self) -> str | None:
        return self._str_response_content

    @response_content.setter
    def response_content(self, str_response_content: str | None) -> None:
        self._str_response_content = str_response_content

    # endregion Properties

    # region Constructor & Special Methods

    def __init__(
        self,
        str_model_name: str,
        str_model_digest: str | None,
        str_content: str | None,
        str_finish_reason: str | None,
        int_prompt_tokens: int | None,
        int_completion_tokens: int | None,
        str_request_content: str | None,
        str_response_content: str | None,
    ) -> None:
        self._str_model_name: str = str_model_name
        self._str_model_digest: str | None = str_model_digest
        self._str_content: str | None = str_content
        self._str_finish_reason: str | None = str_finish_reason
        self._int_prompt_tokens: int | None = int_prompt_tokens
        self._int_completion_tokens: int | None = int_completion_tokens
        self._str_request_content: str | None = str_request_content
        self._str_response_content: str | None = str_response_content

    # endregion Constructor & Special Methods
