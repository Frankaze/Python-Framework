"""Repository foundation for definition data identified by business keys."""

from framework_repository.models.entity_base import EntityBase
from framework_repository.repositories.standard_repository_base import (
    StandardRepositoryBase,
)


class DefinitionRepositoryBase[TEntity: EntityBase](StandardRepositoryBase[TEntity]):
    """Extend common operations with application-specific business-key lookups."""
