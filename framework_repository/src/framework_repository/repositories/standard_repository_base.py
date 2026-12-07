"""Common parent for repositories that follow the data classifications."""

from framework_repository.models.entity_base import EntityBase
from framework_repository.repositories.repository_base import RepositoryBase


class StandardRepositoryBase[TEntity: EntityBase](RepositoryBase[TEntity]):
    """Share repository operations across definition, transaction and identity data."""
