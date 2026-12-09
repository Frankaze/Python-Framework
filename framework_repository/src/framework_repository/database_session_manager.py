"""Process-wide Engine and Session factory ownership shared by application models."""

from collections.abc import Callable
from threading import Lock

from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from framework_repository.cache_transaction import _STR_CACHE_CONFIG
from framework_repository.repository_cache import RepositoryCache
from framework_utility.log.logger_mixin import LoggerMixin


class DatabaseSessionManager(LoggerMixin):
    """Lazily own one Engine and its Session factory for a whole process.

    Create one instance per database in the application's composition root and
    pass it to every model, so all models share a single connection pool. The
    factory must return a new Engine; settings, database URLs, pool sizes and
    driver choices belong to the application. Session factories may be
    shared; individual Sessions must not be shared across concurrent work.
    """

    # region Properties

    @property
    def session_factory(self) -> sessionmaker[Session]:
        """Create and cache the Engine and factory under a lock on first access.

        Accessing the factory does not open a database connection.
        """
        with self._lock:
            if self._fnc_session_factory is not None:
                return self._fnc_session_factory

            self._engine = self._fnc_engine_factory()
            self._fnc_session_factory = sessionmaker(
                bind=self._engine,
                info={_STR_CACHE_CONFIG: self._cache}
                if self._cache is not None
                else None,
            )
            # The URL is never logged because it can carry credentials.
            self._logger.debug(
                "Created database engine dialect=%s", self._engine.dialect.name
            )
            return self._fnc_session_factory

    # endregion Properties

    # region Constructor & Special Methods

    def __init__(
        self,
        fnc_engine_factory: Callable[[], Engine],
        *,
        cache: RepositoryCache | None = None,
    ) -> None:
        self._fnc_engine_factory: Callable[[], Engine] = fnc_engine_factory
        self._cache: RepositoryCache | None = cache
        self._engine: Engine | None = None
        self._fnc_session_factory: sessionmaker[Session] | None = None
        self._lock: Lock = Lock()

    # endregion Constructor & Special Methods

    # region Public Methods

    def close(self) -> None:
        """Dispose the cached Engine after all operations have finished.

        Call once from application shutdown, not after each request. Repeated
        calls are safe; later factory access initializes a new Engine.
        """
        with self._lock:
            if self._engine is not None:
                self._engine.dispose()
                self._logger.debug("Disposed database engine")
            self._engine = None
            self._fnc_session_factory = None

    # endregion Public Methods
