"""Cache-aside reads and versioned invalidation for Repository projections."""

from collections.abc import Callable, Mapping
from functools import wraps
from inspect import BoundArguments, Signature, signature
from json import dumps, loads
from typing import Concatenate, Protocol
from urllib.parse import quote
from uuid import uuid4

from sqlalchemy.orm import Session

from framework_repository.cache_transaction import _CacheTransaction
from framework_utility.log.logger_mixin import LoggerMixin

_READ_SCRIPT: str = """
local version = redis.call('GET', KEYS[1])
if not version then
    version = ARGV[1]
    redis.call('SET', KEYS[1], version)
end
local value = redis.call('GET', KEYS[2])
local prefix = version .. ':'
if value and string.sub(value, 1, #prefix) == prefix then
    return {version, string.sub(value, #prefix + 1)}
end
return {version, false}
"""
_FILL_SCRIPT: str = """
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('SET', KEYS[2], ARGV[1] .. ':' .. ARGV[2], 'EX', ARGV[3])
end
return false
"""
_INVALIDATE_SCRIPT: str = "return redis.call('SET', KEYS[1], ARGV[1])"


class RedisScriptClientProtocol(Protocol):
    """Run synchronous Redis scripts with bytes or decoded string replies."""

    # region Public Methods

    def eval(
        self, script: str, numkeys: int, *keys_and_args: str | bytes | int
    ) -> object: ...

    # endregion Public Methods


class RepositoryCache(LoggerMixin):
    """Share a cache and an entity-to-resource mapping across an application's UoWs."""

    # region Constructor & Special Methods

    def __init__(
        self,
        client: RedisScriptClientProtocol,
        str_project: str,
        dic_entity_resources: Mapping[type, tuple[str, ...]],
    ) -> None:
        self._client: RedisScriptClientProtocol = client
        self._str_project: str = str_project
        self._dic_entity_resources: dict[type, tuple[str, ...]] = dict(
            dic_entity_resources
        )

    # endregion Constructor & Special Methods

    # region Public Methods

    def get_or_load[TResult](
        self,
        str_resource: str,
        str_query_key: str,
        int_ttl_seconds: int,
        fnc_load: Callable[[], TResult],
    ) -> TResult:
        """Read a JSON projection or load once and return the original DB result."""
        if int_ttl_seconds <= 0:
            return fnc_load()
        _str_scope: str = f"{self._str_project}:{str_resource}"
        _str_key: str = f"{_str_scope}:{str_query_key}"
        try:
            _obj_reply: object = self._client.eval(
                _READ_SCRIPT, 2, _str_scope, _str_key, uuid4().hex
            )
            if not isinstance(_obj_reply, (list, tuple)) or len(_obj_reply) != 2:
                raise TypeError("Expected a Redis version and payload.")
            _obj_version: object
            _obj_payload: object
            _obj_version, _obj_payload = _obj_reply
            if not isinstance(_obj_version, (str, bytes)):
                raise TypeError("Expected a Redis version.")
            _version: str | bytes | None = _obj_version
            if isinstance(_obj_payload, (str, bytes)):
                return loads(_obj_payload)
            if _obj_payload is not None:
                raise TypeError("Expected a Redis payload or a cache miss.")
        except Exception as _exc_error:  # noqa: BLE001 - Client errors vary by provider.
            self._logger.warning(
                "Repository cache read failed scope=%s error=%s",
                _str_scope,
                type(_exc_error).__name__,
            )
            _version = None

        _result: TResult = fnc_load()
        try:
            if _version is not None and _is_json_value(_result):
                self._client.eval(
                    _FILL_SCRIPT,
                    2,
                    _str_scope,
                    _str_key,
                    _version,
                    dumps(_result, allow_nan=False, separators=(",", ":")),
                    int_ttl_seconds,
                )
        except Exception as _exc_error:  # noqa: BLE001 - Keep the successful DB read.
            self._logger.warning(
                "Repository cache fill failed scope=%s error=%s",
                _str_scope,
                type(_exc_error).__name__,
            )
        return _result

    def invalidate(self, *tpl_str_resources: str) -> None:
        """Rotate each scope once after its database changes have committed."""
        _str_resource: str
        for _str_resource in sorted(set(tpl_str_resources)):
            _str_scope: str = f"{self._str_project}:{_str_resource}"
            try:
                self._client.eval(_INVALIDATE_SCRIPT, 1, _str_scope, uuid4().hex)
            except Exception as _exc_error:  # noqa: BLE001 - The database has committed.
                self._logger.error(
                    "Repository cache invalidation failed scope=%s error=%s",
                    _str_scope,
                    type(_exc_error).__name__,
                )

    # endregion Public Methods

    # region Internal Methods

    def _resources_for(self, typ_entity: type) -> set[str]:
        _typ_base: type
        return {
            _str_resource
            for _typ_base in typ_entity.__mro__
            for _str_resource in self._dic_entity_resources.get(_typ_base, ())
        }

    # endregion Internal Methods


class _CachedRepositoryProtocol(Protocol):
    @property
    def _sqls(self) -> Session: ...


def cached[TRepository: _CachedRepositoryProtocol, **P, TResult](
    str_resource: str, *, int_ttl_seconds: int
) -> Callable[
    [Callable[Concatenate[TRepository, P], TResult]],
    Callable[Concatenate[TRepository, P], TResult],
]:
    """Opt a dedicated read-only Repo method returning a JSON projection into caching.

    Use stable, scalar arguments. A truthy bol_for_update opts out. An existing
    Session transaction always reads from the database.
    """

    def _decorate(
        fnc_method: Callable[Concatenate[TRepository, P], TResult],
    ) -> Callable[Concatenate[TRepository, P], TResult]:
        _signature: Signature = signature(fnc_method)

        @wraps(fnc_method)
        def _call(repo: TRepository, /, *args: P.args, **kwargs: P.kwargs) -> TResult:
            _sqls_session: Session = repo._sqls
            _cache_transaction: _CacheTransaction | None = _CacheTransaction.get(
                _sqls_session
            )
            if (
                _cache_transaction is None
                or _sqls_session.in_transaction()
                or int_ttl_seconds <= 0
            ):
                return fnc_method(repo, *args, **kwargs)

            _bound_arguments: BoundArguments = _signature.bind(repo, *args, **kwargs)
            _bound_arguments.apply_defaults()
            if _bound_arguments.arguments.get("bol_for_update"):
                return fnc_method(repo, *args, **kwargs)
            _lst_str_parts: list[str] = [fnc_method.__name__]
            _str_name: str
            _obj_value: object
            for _str_name, _obj_value in tuple(_bound_arguments.arguments.items())[1:]:
                _str_value: str | None = _encode_argument(_str_name, _obj_value)
                if _str_value is None:
                    return fnc_method(repo, *args, **kwargs)
                _lst_str_parts.append(f"{_str_name}={_str_value}")

            return _cache_transaction.cache.get_or_load(
                str_resource,
                ":".join(_lst_str_parts),
                int_ttl_seconds,
                lambda: fnc_method(repo, *args, **kwargs),
            )

        return _call

    return _decorate


def _encode_argument(str_name: str, obj_value: object) -> str | None:
    if obj_value is None:
        return "~null"
    if type(obj_value) is bool:
        return "~true" if obj_value else "~false"
    if type(obj_value) is int:
        return str(obj_value) if str_name.startswith("int_") else f"~int{obj_value}"
    if type(obj_value) is str:
        try:
            _str_value: str = quote(obj_value, safe="").replace("~", "%7E")
        except UnicodeEncodeError:
            return None
        return f"~str{_str_value}" if str_name.startswith("int_") else _str_value
    return None


def _is_json_value(obj_value: object) -> bool:
    """Accept only values that keep their Python shape through JSON."""
    if obj_value is None or type(obj_value) in (bool, int, float, str):
        return True
    if type(obj_value) is list:
        return all(_is_json_value(_obj_item) for _obj_item in obj_value)
    if type(obj_value) is dict:
        return all(
            type(_obj_key) is str and _is_json_value(_obj_item)
            for _obj_key, _obj_item in obj_value.items()
        )
    return False
