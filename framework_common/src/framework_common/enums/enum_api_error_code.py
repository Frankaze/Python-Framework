"""Shared API error codes and standard localized messages."""

from enum import Enum

from framework_common.enums.enum_language import EnumLanguage


class EnumApiErrorCode(Enum):
    """Define public API error identifiers independently of HTTP status codes."""

    # region Constants

    API_RETIRED: str = "API_RETIRED"
    TOKEN_INVALID: str = "TOKEN_INVALID"
    SIGN_IN_REQUIRED: str = "SIGN_IN_REQUIRED"
    ACCESS_LEVEL_INSUFFICIENT: str = "ACCESS_LEVEL_INSUFFICIENT"
    SIGN_IN_FAILED: str = "SIGN_IN_FAILED"
    ACCOUNT_LOCKED: str = "ACCOUNT_LOCKED"
    ACCOUNT_UNAVAILABLE: str = "ACCOUNT_UNAVAILABLE"

    # endregion Constants

    # region Properties

    @property
    def message_en(self) -> str:
        """Return the standard English message for this error code."""
        _dic_messages: dict[EnumApiErrorCode, str] = {
            EnumApiErrorCode.API_RETIRED: "This API endpoint has been retired.",
            EnumApiErrorCode.TOKEN_INVALID: "Invalid authentication token.",
            EnumApiErrorCode.SIGN_IN_REQUIRED: "Sign in to use this API endpoint.",
            EnumApiErrorCode.ACCESS_LEVEL_INSUFFICIENT: (
                "Your access level does not allow this API endpoint."
            ),
            EnumApiErrorCode.SIGN_IN_FAILED: "The user name or password is incorrect.",
            EnumApiErrorCode.ACCOUNT_LOCKED: "This account is locked.",
            EnumApiErrorCode.ACCOUNT_UNAVAILABLE: (
                "This account is not active and cannot sign in."
            ),
        }
        return _dic_messages[self]

    @property
    def message_zh_tw(self) -> str:
        """Return the standard Traditional Chinese message for this error code."""
        _dic_messages: dict[EnumApiErrorCode, str] = {
            EnumApiErrorCode.API_RETIRED: "此 API 端點已停止服務。",
            EnumApiErrorCode.TOKEN_INVALID: "驗證權杖無效。",
            EnumApiErrorCode.SIGN_IN_REQUIRED: "請先登入才能使用此 API 端點。",
            EnumApiErrorCode.ACCESS_LEVEL_INSUFFICIENT: "您的存取等級無法使用此 API 端點。",
            EnumApiErrorCode.SIGN_IN_FAILED: "帳號或密碼錯誤。",
            EnumApiErrorCode.ACCOUNT_LOCKED: "此帳號已鎖定。",
            EnumApiErrorCode.ACCOUNT_UNAVAILABLE: "此帳號尚未啟用或已關閉，無法登入。",
        }
        return _dic_messages[self]

    @property
    def message_ko_kr(self) -> str:
        """Return the standard Korean message for this error code."""
        _dic_messages: dict[EnumApiErrorCode, str] = {
            EnumApiErrorCode.API_RETIRED: "이 API 엔드포인트는 더 이상 제공되지 않습니다.",
            EnumApiErrorCode.TOKEN_INVALID: "유효하지 않은 인증 토큰입니다.",
            EnumApiErrorCode.SIGN_IN_REQUIRED: "이 API 엔드포인트를 사용하려면 로그인하세요.",
            EnumApiErrorCode.ACCESS_LEVEL_INSUFFICIENT: (
                "현재 접근 수준으로는 이 API 엔드포인트를 사용할 수 없습니다."
            ),
            EnumApiErrorCode.SIGN_IN_FAILED: "아이디 또는 비밀번호가 올바르지 않습니다.",
            EnumApiErrorCode.ACCOUNT_LOCKED: "이 계정은 잠겨 있습니다.",
            EnumApiErrorCode.ACCOUNT_UNAVAILABLE: (
                "이 계정은 활성 상태가 아니어서 로그인할 수 없습니다."
            ),
        }
        return _dic_messages[self]

    # endregion Properties

    # region Public Methods

    def get_message(self, enm_language: EnumLanguage = EnumLanguage.EN_US) -> str:
        """Return the standard message in the explicitly selected language."""
        _dic_messages: dict[EnumLanguage, str] = {
            EnumLanguage.EN_US: self.message_en,
            EnumLanguage.ZH_TW: self.message_zh_tw,
            EnumLanguage.KO_KR: self.message_ko_kr,
        }
        return _dic_messages[enm_language]

    # endregion Public Methods
