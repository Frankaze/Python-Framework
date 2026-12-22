"""Input and output of one job execution attempt."""

from dataclasses import dataclass
from datetime import datetime

from framework_common.enums.job.enum_job_execution_status import (
    EnumJobExecutionStatus,
)
from framework_common.enums.job.enum_job_trigger_type import EnumJobTriggerType


@dataclass(frozen=True, slots=True, kw_only=True)
class VmjbExecutionContext:
    """Identify the running attempt; every datetime is UTC-aware.

    ``schedule_at`` is the planned time and is ``None`` for a manual trigger.
    """

    # region Properties

    execution_id: int
    job_key: str
    trigger_type: EnumJobTriggerType
    schedule_at: datetime | None
    start_at: datetime

    # endregion Properties


@dataclass(frozen=True, slots=True, kw_only=True)
class VmjbExecutionResult:
    """Carry the outcome of a finished attempt.

    ``response`` is the API response body or the JSON text of a service result;
    ``None`` means that nothing was returned.
    """

    # region Properties

    status: EnumJobExecutionStatus
    response: str | None = None
    result_summary: str | None = None

    # endregion Properties
