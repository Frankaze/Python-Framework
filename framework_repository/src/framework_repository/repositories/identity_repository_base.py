"""Repository foundation for identity data identified by UUID keys."""

from uuid import UUID

from sqlalchemy.orm.interfaces import ORMOption

from framework_repository.models.entity_base import EntityBase
from framework_repository.repositories.standard_repository_base import (
    StandardRepositoryBase,
)


class IdentityRepositoryBase[TEntity: EntityBase](StandardRepositoryBase[TEntity]):
    """Add UUID primary-key access to the shared repository operations.

    Identity data is created at runtime, has no meaningful order, and may expose
    its key outside the application, so it uses a random UUID instead of an
    integer sequence. The key column is named per table, such as user_uuid.
    """

    # region Public Methods

    def get_by_uuid(
        self, uuid_key: UUID, *, lst_ormo_options: list[ORMOption] | None = None
    ) -> TEntity | None:
        """Load by UUID, refreshing cached entities when loader options are supplied."""
        return self._sqls.get(
            self._typ_entity,
            uuid_key,
            options=lst_ormo_options,
            populate_existing=bool(lst_ormo_options),
        )

    # endregion Public Methods
