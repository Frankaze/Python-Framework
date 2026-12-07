"""Carry a caller's UUID through an operation and its database session."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar, Token
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.orm import Session


@dataclass
class _AuditContext:
    user_uuid: UUID


# Synchronous dependencies and handlers can share the holder across workers.
_AUDIT_CONTEXT: ContextVar[_AuditContext | None] = ContextVar(
    "framework_audit_context", default=None
)
_STR_AUDIT_USER_KEY: str = "framework_audit_user_uuid"


@contextmanager
def audit_user_scope(uuid_user: UUID) -> Iterator[None]:
    """Establish an isolated default actor for one operation."""
    _token: Token[_AuditContext | None] = _AUDIT_CONTEXT.set(_AuditContext(uuid_user))
    try:
        yield
    finally:
        _AUDIT_CONTEXT.reset(_token)


def set_scoped_audit_user(uuid_user: UUID) -> None:
    """Record the authenticated identity in the active operation scope."""
    _audit_context: _AuditContext | None = _AUDIT_CONTEXT.get()
    if _audit_context is not None:
        _audit_context.user_uuid = uuid_user


def get_audit_user(sqls_session: Session, *, uuid_default: UUID | None = None) -> UUID:
    """Resolve the session actor, the operation actor, or an application default."""
    _uuid_user: UUID | None = sqls_session.info.get(_STR_AUDIT_USER_KEY)
    if _uuid_user is not None:
        return _uuid_user
    _audit_context: _AuditContext | None = _AUDIT_CONTEXT.get()
    if _audit_context is not None:
        return _audit_context.user_uuid
    if uuid_default is None:
        raise ValueError("A user UUID is required to write an audited entity.")
    return uuid_default


def set_session_audit_user(sqls_session: Session, uuid_user: UUID) -> None:
    """Attribute a transaction to a specific identity."""
    sqls_session.info[_STR_AUDIT_USER_KEY] = uuid_user
