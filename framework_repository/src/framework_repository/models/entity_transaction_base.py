"""Standard transaction entities with generated integer identifiers."""

from sqlalchemy import Boolean, Identity, Integer, text
from sqlalchemy.orm import Mapped, mapped_column

from framework_repository.models.entity_standard_base import EntityStandardBase


class EntityTransactionBase(EntityStandardBase):
    """Use a generated integer ID and retain the soft-delete flag."""

    # region Properties

    id: Mapped[int] = mapped_column(Integer, Identity(always=True), primary_key=True)
    is_deleted: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("FALSE")
    )

    # endregion Properties
