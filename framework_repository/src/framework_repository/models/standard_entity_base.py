"""Standard fields and ORM auditing for application entities."""

from datetime import UTC, datetime
from typing import ClassVar
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Uuid, event, inspect, text
from sqlalchemy.orm import Mapped, Session, UOWTransaction, declared_attr, mapped_column

from framework_common.functions import function_datetime
from framework_repository.audit_context import get_audit_user
from framework_repository.models.entity_base import EntityBase


class StandardEntityBase(EntityBase):
    """Map the four common audit columns with application-supplied identities."""

    # region Attributes

    audit_user_fk_target: ClassVar[str | None] = None
    default_audit_user_uuid: ClassVar[UUID | None] = None

    # endregion Attributes

    # region Properties

    create_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("(now() AT TIME ZONE 'utc')")
    )

    @declared_attr
    def create_user(cls) -> Mapped[UUID]:
        return cls._map_audit_user("create_user")

    update_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("(now() AT TIME ZONE 'utc')")
    )

    @declared_attr
    def update_user(cls) -> Mapped[UUID]:
        return cls._map_audit_user("update_user")

    # endregion Properties

    # region Internal Methods

    @classmethod
    def _map_audit_user(cls, str_column: str) -> Mapped[UUID]:
        _str_target: str | None = cls.audit_user_fk_target
        if _str_target is None:
            return mapped_column(Uuid, nullable=False)
        _str_table: str
        _str_reference_column: str
        _str_table, _str_reference_column = _str_target.rsplit(".", 1)
        _str_constraint: str = f"FK_{_str_table.rsplit('.', 1)[-1]}_col_{_str_reference_column}_{str_column}"
        return mapped_column(
            Uuid, ForeignKey(_str_target, name=_str_constraint), nullable=False
        )

    # endregion Internal Methods


@event.listens_for(Session, "before_flush")
def _stamp_audit_fields(
    sqls_session: Session,
    uow_transaction: UOWTransaction,
    obj_instances: object,
) -> None:
    """Stamp ORM writes and preserve update times assigned by the service."""
    _obj_entity: object
    for _obj_entity in sqls_session.new:
        if isinstance(_obj_entity, StandardEntityBase):
            _uuid_user: UUID = get_audit_user(
                sqls_session, uuid_default=_obj_entity.default_audit_user_uuid
            )
            _obj_entity.create_user = _uuid_user
            _obj_entity.update_user = _uuid_user

    for _obj_entity in sqls_session.dirty:
        if isinstance(_obj_entity, StandardEntityBase) and sqls_session.is_modified(
            _obj_entity, include_collections=False
        ):
            _obj_entity.update_user = get_audit_user(
                sqls_session, uuid_default=_obj_entity.default_audit_user_uuid
            )
            if not inspect(_obj_entity).attrs.update_at.history.has_changes():
                _obj_entity.update_at = function_datetime.to_utc_naive(
                    datetime.now(UTC)
                )
