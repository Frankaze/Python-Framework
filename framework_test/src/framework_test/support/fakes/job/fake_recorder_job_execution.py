"""In-memory fake for the job execution recorder."""

from dataclasses import dataclass
from datetime import datetime
from threading import Event

from framework_common.enums.job.enum_job_trigger_type import EnumJobTriggerType
from framework_job.viewmodels.vmjb_execution import VmjbExecutionResult


@dataclass(kw_only=True)
class FakeJobExecution:
    """Hold one execution record; result is None while it is running."""

    # region Properties

    job_key: str
    trigger_type: EnumJobTriggerType
    schedule_at: datetime | None
    start_at: datetime
    result: VmjbExecutionResult | None = None
    finish_at: datetime | None = None

    # endregion Properties


class FakeRecorderJobExecution:
    """Keep execution records in a dictionary and signal each finish."""

    # region Constants

    FIRST_ID: int = 101

    # endregion Constants

    # region Properties

    @property
    def executions(self) -> dict[int, FakeJobExecution]:
        """Return every record by execution ID."""
        return self._dic_executions

    @property
    def interrupted_at(self) -> list[datetime]:
        """Return the time passed to each interrupt_stale() call."""
        return self._lst_dt_interrupted_at

    @property
    def finished(self) -> Event:
        """Return the event set after finish(), for scheduled executions."""
        return self._event_finished

    # endregion Properties

    # region Constructor & Special Methods

    def __init__(self, exc_finish_error: Exception | None = None) -> None:
        self._exc_finish_error: Exception | None = exc_finish_error
        self._dic_executions: dict[int, FakeJobExecution] = {}
        self._lst_dt_interrupted_at: list[datetime] = []
        self._event_finished: Event = Event()

    # endregion Constructor & Special Methods

    # region Public Methods

    def start(
        self,
        str_job_key: str,
        enm_trigger_type: EnumJobTriggerType,
        dt_schedule_at: datetime | None,
        dt_start_at: datetime,
    ) -> int:
        """Store a running record and return its ID."""
        _int_execution_id: int = self.FIRST_ID + len(self._dic_executions)
        self._dic_executions[_int_execution_id] = FakeJobExecution(
            job_key=str_job_key,
            trigger_type=enm_trigger_type,
            schedule_at=dt_schedule_at,
            start_at=dt_start_at,
        )
        return _int_execution_id

    def finish(
        self,
        int_execution_id: int,
        vmjb_result: VmjbExecutionResult,
        dt_finish_at: datetime,
    ) -> None:
        """Store the outcome, or raise the configured error."""
        if self._exc_finish_error is not None:
            raise self._exc_finish_error
        self._dic_executions[int_execution_id].result = vmjb_result
        self._dic_executions[int_execution_id].finish_at = dt_finish_at
        self._event_finished.set()

    def interrupt_stale(self, dt_interrupted_at: datetime) -> int:
        """Record the call and report no leftover execution."""
        self._lst_dt_interrupted_at.append(dt_interrupted_at)
        return 0

    # endregion Public Methods
