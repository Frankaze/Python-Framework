"""Job definition supplied by the application to the scheduler."""

from dataclasses import dataclass

from framework_common.enums.enum_job_execution_type import EnumJobExecutionType


@dataclass(frozen=True, slots=True, kw_only=True)
class VmjbDefinition:
    """Describe one job: how it runs and when it is scheduled.

    ``api_url`` is required for API jobs. ``cron_expression`` is ``None`` for a
    job that only runs manually; otherwise ``time_zone`` is a required IANA key.
    """

    # region Properties

    job_key: str
    execution_type: EnumJobExecutionType
    api_url: str | None
    cron_expression: str | None
    time_zone: str | None
    is_enabled: bool

    # endregion Properties
