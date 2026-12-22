"""Contract for persisting job execution records."""

from datetime import datetime
from typing import Protocol

from framework_common.enums.job.enum_job_trigger_type import EnumJobTriggerType
from framework_job.viewmodels.vmjb_execution import VmjbExecutionResult


class RecorderJobExecutionProtocol(Protocol):
    """Write execution records, each call in its own committed transaction.

    Every datetime passed in is UTC-aware. Calls may arrive concurrently from
    several worker threads.
    """

    # region Public Methods

    def start(
        self,
        str_job_key: str,
        enm_trigger_type: EnumJobTriggerType,
        dt_schedule_at: datetime | None,
        dt_start_at: datetime,
    ) -> int:
        """Commit a new Running record and return its ID."""
        ...

    def finish(
        self,
        int_execution_id: int,
        vmjb_result: VmjbExecutionResult,
        dt_finish_at: datetime,
    ) -> None:
        """Commit the outcome and finish time of a started record."""
        ...

    def interrupt_stale(self, dt_interrupted_at: datetime) -> int:
        """Mark leftover Running records as Interrupted and return their count.

        The time is when the leftovers were found, not when they stopped, so
        leave their finish time empty. The scheduler cannot tell a leftover from
        a manual run still active in another process; the implementation decides
        which records are stale.
        """
        ...

    # endregion Public Methods
