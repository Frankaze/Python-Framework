"""Standard entities with application-named UUID primary keys."""

from sqlalchemy import Boolean, text
from sqlalchemy.orm import Mapped, mapped_column

from framework_repository.models.standard_entity_base import StandardEntityBase


class IdentityEntityBase(StandardEntityBase):
    """Retain the soft-delete flag and let each table name its UUID key."""

    # region Properties

    is_deleted: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("FALSE")
    )

    # endregion Properties
