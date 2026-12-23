"""Track Repository cache invalidations in the UoW-owned Session."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import event, inspect
from sqlalchemy.exc import InvalidRequestError
from sqlalchemy.orm import Session, SessionTransaction, UOWTransaction

if TYPE_CHECKING:
    from framework_repository.repository_cache import RepositoryCache

_STR_CACHE_CONFIG: str = "framework_repository_cache_config"
_STR_CACHE_TRANSACTION: str = "framework_repository_cache_transaction"


class _CacheTransaction:
    """Collect scopes by ORM transaction, including explicitly used savepoints."""

    # region Properties

    @property
    def cache(self) -> RepositoryCache:
        return self._cache

    # endregion Properties

    # region Constructor & Special Methods

    def __init__(self, cache: RepositoryCache) -> None:
        self._cache: RepositoryCache = cache
        self._dic_scopes: dict[SessionTransaction, set[str]] = {}
        self._set_str_committed: set[str] = set()

    # endregion Constructor & Special Methods

    # region Public Methods

    @staticmethod
    def attach(sqls_session: Session) -> None:
        _cache: RepositoryCache | None = sqls_session.info.get(_STR_CACHE_CONFIG)
        if _cache is not None:
            sqls_session.info[_STR_CACHE_TRANSACTION] = _CacheTransaction(_cache)

    @staticmethod
    def get(sqls_session: Session) -> _CacheTransaction | None:
        return sqls_session.info.get(_STR_CACHE_TRANSACTION)

    @staticmethod
    def detach(sqls_session: Session) -> None:
        sqls_session.info.pop(_STR_CACHE_TRANSACTION, None)

    def mark_changed(self, sqls_session: Session, *tpl_str_resources: str) -> None:
        if not tpl_str_resources:
            return
        _sqlstxn_current: SessionTransaction | None = (
            sqls_session.get_nested_transaction() or sqls_session.get_transaction()
        )
        if _sqlstxn_current is None:
            raise InvalidRequestError(
                "Cache invalidation requires an active transaction."
            )
        self._dic_scopes.setdefault(_sqlstxn_current, set()).update(tpl_str_resources)

    def reset_committed(self) -> None:
        self._set_str_committed.clear()

    def invalidate_committed(self) -> None:
        _set_str_committed: set[str] = self._set_str_committed
        self._set_str_committed = set()
        self._cache.invalidate(*_set_str_committed)

    # endregion Public Methods

    # region Internal Methods

    def _collect(self, sqls_session: Session, obj_entity: object) -> None:
        self.mark_changed(sqls_session, *self._cache._resources_for(type(obj_entity)))

    def _record_commit(self, sqls_session: Session) -> None:
        _sqlstxn_nested: SessionTransaction | None = (
            sqls_session.get_nested_transaction()
        )
        if _sqlstxn_nested is not None:
            _sqlstxn_parent: SessionTransaction | None = _sqlstxn_nested.parent
            _set_str_resources: set[str] | None = self._dic_scopes.get(_sqlstxn_nested)
            if _sqlstxn_parent is not None and _set_str_resources:
                self._dic_scopes.setdefault(_sqlstxn_parent, set()).update(
                    _set_str_resources
                )
            return

        _sqlstxn_root: SessionTransaction | None = sqls_session.get_transaction()
        if _sqlstxn_root is not None:
            self._set_str_committed.update(self._dic_scopes.get(_sqlstxn_root, ()))

    # endregion Internal Methods


@event.listens_for(Session, "after_flush")
def _collect_written_entities(
    sqls_session: Session, uowtxn_flush: UOWTransaction
) -> None:
    """Read ORM histories after the audit hook and before flush resets them."""
    _cache_transaction: _CacheTransaction | None = _CacheTransaction.get(sqls_session)
    if _cache_transaction is None:
        return

    _obj_entity: object
    for _obj_entity in sqls_session.new:
        if inspect(_obj_entity) in uowtxn_flush.states:
            _cache_transaction._collect(sqls_session, _obj_entity)
    for _obj_entity in sqls_session.dirty:
        if inspect(_obj_entity) in uowtxn_flush.states and sqls_session.is_modified(
            _obj_entity, include_collections=False
        ):
            _cache_transaction._collect(sqls_session, _obj_entity)


@event.listens_for(Session, "persistent_to_deleted")
def _collect_deleted_entity(sqls_session: Session, obj_entity: object) -> None:
    """Include ORM deletes discovered while flushing cascades and orphans."""
    _cache_transaction: _CacheTransaction | None = _CacheTransaction.get(sqls_session)
    if _cache_transaction is not None:
        _cache_transaction._collect(sqls_session, obj_entity)


@event.listens_for(Session, "after_commit")
def _record_committed_scopes(sqls_session: Session) -> None:
    _cache_transaction: _CacheTransaction | None = _CacheTransaction.get(sqls_session)
    if _cache_transaction is not None:
        _cache_transaction._record_commit(sqls_session)


@event.listens_for(Session, "after_transaction_end")
def _discard_transaction_scopes(
    sqls_session: Session, sqlstxn_ended: SessionTransaction
) -> None:
    _cache_transaction: _CacheTransaction | None = _CacheTransaction.get(sqls_session)
    if _cache_transaction is not None:
        _cache_transaction._dic_scopes.pop(sqlstxn_ended, None)
