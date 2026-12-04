"""Shared database access for API models through an application-owned manager."""

from sqlalchemy.orm import Session, sessionmaker

from framework_repository.database_session_manager import DatabaseSessionManager
from framework_utility.log.logger_mixin import LoggerMixin


class ModelBase(LoggerMixin):
    """Use the process-wide DatabaseSessionManager supplied by the application.

    Models do not own an Engine. The application creates one manager in its
    composition root, passes it to every model, and closes it once from its
    lifespan shutdown.
    """

    # region Constructor & Special Methods

    def __init__(self, dsm_session: DatabaseSessionManager) -> None:
        self._dsm_session: DatabaseSessionManager = dsm_session

    # endregion Constructor & Special Methods

    # region Internal Methods

    def _create_session_factory(self) -> sessionmaker[Session]:
        """Return the shared factory without opening a Session."""
        return self._dsm_session.session_factory

    # endregion Internal Methods
