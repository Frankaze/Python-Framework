"""Offline fakes for the Unit of Work and its SQLAlchemy Session."""

from types import TracebackType
from typing import Protocol, Self


class EntityWithIdProtocol(Protocol):
    """Describe an entity whose integer ID is assigned when it is added."""

    id: int


class FakeSession:
    """Stand in for a SQLAlchemy Session: record adds and assign IDs."""

    # region Constants

    FIRST_ID: int = 101

    # endregion Constants

    # region Properties

    @property
    def info(self) -> dict[str, object]:
        """Return the per-session dictionary used for audit and cache state."""
        return self._dic_info

    @property
    def added(self) -> list[EntityWithIdProtocol]:
        """Return every entity passed to add() in call order."""
        return self._lst_ent_added

    # endregion Properties

    # region Constructor & Special Methods

    def __init__(self) -> None:
        self._dic_info: dict[str, object] = {}
        self._lst_ent_added: list[EntityWithIdProtocol] = []
        self._int_next_id: int = FakeSession.FIRST_ID

    # endregion Constructor & Special Methods

    # region Public Methods

    def add(self, ent_added: EntityWithIdProtocol) -> None:
        """Assign the next ID like an INSERT ... RETURNING and record the entity."""
        ent_added.id = self._int_next_id
        self._int_next_id += 1
        self._lst_ent_added.append(ent_added)

    def connection(self, **dic_options: object) -> None:
        """Accept connection options without opening a connection."""

    # endregion Public Methods


class FakeUow:
    """Stand in for UnitOfWork and count transaction calls."""

    # region Properties

    @property
    def session(self) -> FakeSession:
        """Return the fake session shared by every repository."""
        return self._fake_session

    @property
    def commit_count(self) -> int:
        """Return how many times commit() was called."""
        return self._int_commit_count

    @property
    def rollback_count(self) -> int:
        """Return how many times rollback() was called."""
        return self._int_rollback_count

    # endregion Properties

    # region Constructor & Special Methods

    def __init__(self) -> None:
        self._fake_session: FakeSession = FakeSession()
        self._int_commit_count: int = 0
        self._int_rollback_count: int = 0

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        typ_exception: type[BaseException] | None,
        exc_exception: BaseException | None,
        trb_traceback: TracebackType | None,
    ) -> None:
        """Never suppress an exception raised inside the block."""

    # endregion Constructor & Special Methods

    # region Public Methods

    def flush(self) -> None:
        """Do nothing; IDs are assigned by FakeSession.add()."""

    def commit(self) -> None:
        """Count the commit."""
        self._int_commit_count += 1

    def rollback(self) -> None:
        """Count the rollback."""
        self._int_rollback_count += 1

    def close(self) -> None:
        """Do nothing; the fake holds no connection."""

    # endregion Public Methods
