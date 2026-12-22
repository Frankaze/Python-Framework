"""Access-level checks that FastAPI runs before an endpoint handler."""

from collections.abc import Callable
from typing import Annotated, Self
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.params import Depends as DependsParam
from fastapi.routing import APIRoute, iter_route_contexts
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from framework_common.enums.enum_access_level import EnumAccessLevel
from framework_common.enums.enum_api_error_code import EnumApiErrorCode
from framework_common.enums.enum_language import EnumLanguage


class Caller:
    """Identify who is calling an endpoint and at which access level.

    A guest has no user key. The class does not depend on FastAPI, so other
    entry points can describe their callers with it as well.
    """

    # region Properties

    @property
    def access_level(self) -> EnumAccessLevel:
        return self._enm_access_level

    @property
    def user_uuid(self) -> UUID | None:
        return self._uuid_user

    # endregion Properties

    # region Constructor & Special Methods

    def __init__(
        self, enm_access_level: EnumAccessLevel, uuid_user: UUID | None = None
    ) -> None:
        self._enm_access_level: EnumAccessLevel = enm_access_level
        self._uuid_user: UUID | None = uuid_user

    def __repr__(self) -> str:
        return (
            f"Caller(access_level={self._enm_access_level.value}, "
            f"user_uuid={self._uuid_user})"
        )

    # endregion Constructor & Special Methods

    # region Public Methods

    @classmethod
    def guest(cls) -> Self:
        """Return a caller who is not signed in."""
        return cls(EnumAccessLevel.GUEST)

    # endregion Public Methods


class AccessLevelGuard:
    """Create per-route access-level dependencies from one caller resolver.

    The application supplies the resolver, which turns the bearer credential
    of a request into a Caller: it receives the value after "Bearer " in the
    Authorization header, or None when there is none. It returns
    Caller.guest() for None and may raise HTTP 401 itself for an invalid
    credential. A level above GUEST
    must come from an authenticated user account; people sign in, and scripts
    or internal sites use a service account's API token. Never derive a level
    from network properties such as the client address. The guard compares
    the caller with each route's minimum level and rejects the request before
    the endpoint runs: HTTP 401 for guests, HTTP 403 for signed-in callers
    below the level.

    Routes above GUEST read the credential through FastAPI's HTTPBearer, so
    OpenAPI declares the Bearer scheme: Swagger UI shows an Authorize button
    and a lock on those routes, and sends the pasted credential with them.
    GUEST routes read the same header directly and carry no lock, because
    anyone may call them.
    """

    # region Constants

    STR_SCHEME_NAME: str = "Bearer"

    # endregion Constants

    # region Constructor & Special Methods

    def __init__(
        self,
        fnc_resolve_caller: Callable[[str | None], Caller],
        enm_language: EnumLanguage = EnumLanguage.EN_US,
    ) -> None:
        self._fnc_resolve_caller: Callable[[str | None], Caller] = fnc_resolve_caller
        self._enm_language: EnumLanguage = enm_language
        # auto_error=False lets the guard answer missing credentials in its
        # own error format instead of HTTPBearer's.
        self._sec_bearer: HTTPBearer = HTTPBearer(
            scheme_name=self.STR_SCHEME_NAME,
            description="Paste the token or API key without the Bearer prefix.",
            auto_error=False,
        )
        self._dic_fnc_checks: dict[EnumAccessLevel, Callable[..., Caller]] = {}

    # endregion Constructor & Special Methods

    # region Public Methods

    def require(self, enm_access_level: EnumAccessLevel) -> DependsParam:
        """Return the dependency that admits callers at enm_access_level or above.

        Use it in a route's or router's dependencies list, or as an Annotated
        parameter to receive the Caller. Each level reuses one callable, so
        FastAPI resolves a route's caller once per request.
        """
        if enm_access_level not in self._dic_fnc_checks:
            self._dic_fnc_checks[enm_access_level] = self._create_check(
                enm_access_level
            )
        return Depends(self._dic_fnc_checks[enm_access_level])

    def audit_routes(
        self, app_api: FastAPI, set_str_excluded_paths: frozenset[str] = frozenset()
    ) -> None:
        """Raise when any API route lacks a require() dependency from this guard.

        Call it once after every router is included. Since FastAPI 0.16x,
        include_router keeps routers nested instead of copying their routes
        into app_api.routes, so the audit walks iter_route_contexts(), the public
        iterator FastAPI's OpenAPI generator uses. Each context carries the
        full path and the dependencies merged from include_router, the router
        and the route. Mounted sub-applications, such as MCP, are not API
        routes and are not checked.
        """
        _set_fnc_checks: set[Callable[..., Caller]] = set(self._dic_fnc_checks.values())
        _lst_str_missing: list[str] = [
            f"{', '.join(sorted(_rtc_route.methods or ()))} {_rtc_route.path}"
            for _rtc_route in iter_route_contexts(app_api.routes)
            if isinstance(_rtc_route.original_route, APIRoute)
            and _rtc_route.path not in set_str_excluded_paths
            and not any(
                _dpt_sub.call in _set_fnc_checks
                for _dpt_sub in _rtc_route.dependant.dependencies
            )
        ]
        if _lst_str_missing:
            raise RuntimeError(
                "API routes without an access level: " + "; ".join(_lst_str_missing)
            )

    # endregion Public Methods

    # region Internal Methods

    def _create_check(self, enm_access_level: EnumAccessLevel) -> Callable[..., Caller]:
        """Build the request-time check for one minimum level."""
        if enm_access_level is EnumAccessLevel.GUEST:

            def _check_guest(request: Request) -> Caller:
                return self._fnc_resolve_caller(self._read_bearer(request))

            return _check_guest

        def _check_access_level(
            hac_credentials: Annotated[
                HTTPAuthorizationCredentials | None, Depends(self._sec_bearer)
            ],
        ) -> Caller:
            _caller: Caller = self._fnc_resolve_caller(
                hac_credentials.credentials if hac_credentials else None
            )
            if _caller.access_level.is_at_least(enm_access_level):
                return _caller
            if _caller.access_level is EnumAccessLevel.GUEST:
                raise self._create_error(
                    status.HTTP_401_UNAUTHORIZED,
                    EnumApiErrorCode.SIGN_IN_REQUIRED,
                    {"WWW-Authenticate": "Bearer"},
                )
            raise self._create_error(
                status.HTTP_403_FORBIDDEN, EnumApiErrorCode.ACCESS_LEVEL_INSUFFICIENT
            )

        return _check_access_level

    @staticmethod
    def _read_bearer(request: Request) -> str | None:
        """Return the Bearer credential of a request, or None without one."""
        _str_scheme, _, _str_credential = request.headers.get(
            "Authorization", ""
        ).partition(" ")
        if _str_scheme.lower() != "bearer" or not _str_credential.strip():
            return None
        return _str_credential.strip()

    def _create_error(
        self,
        int_status_code: int,
        enm_error: EnumApiErrorCode,
        dic_headers: dict[str, str] | None = None,
    ) -> HTTPException:
        """Build an error in the Framework's code and message format."""
        return HTTPException(
            status_code=int_status_code,
            detail={
                "code": enm_error.value,
                "message": enm_error.get_message(self._enm_language),
            },
            headers=dic_headers,
        )

    # endregion Internal Methods
