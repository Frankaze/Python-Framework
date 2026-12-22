"""Schedule registered jobs and record every execution."""

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from logging import INFO, WARNING
from zoneinfo import ZoneInfo

from apscheduler.executors.pool import ThreadPoolExecutor
from apscheduler.job import Job
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from framework_common.enums.enum_job_execution_type import EnumJobExecutionType
from framework_common.enums.job.enum_job_execution_status import (
    EnumJobExecutionStatus,
)
from framework_common.enums.job.enum_job_trigger_type import EnumJobTriggerType
from framework_common.functions.function_datetime import to_utc_aware
from framework_job.jobs.job_api_base import JobApiBase
from framework_job.jobs.job_base import JobBase
from framework_job.jobs.job_service_base import JobServiceBase
from framework_job.protocols.provider_api_auth_protocol import (
    ProviderApiAuthProtocol,
)
from framework_job.protocols.provider_job_definition_protocol import (
    ProviderJobDefinitionProtocol,
)
from framework_job.protocols.recorder_job_execution_protocol import (
    RecorderJobExecutionProtocol,
)
from framework_job.viewmodels.vmjb_definition import VmjbDefinition
from framework_job.viewmodels.vmjb_execution import (
    VmjbExecutionContext,
    VmjbExecutionResult,
)
from framework_utility.log.logger_mixin import LoggerMixin


class JobScheduler(LoggerMixin):
    """Run registered jobs on their cron schedules or on demand.

    Construction starts nothing, so a CLI can register jobs and call run_now()
    without background scheduling. start() returns immediately and jobs run on
    daemon threads; the entry point keeps the process alive.
    """

    # region Constants

    MAX_SUMMARY_LENGTH: int = 1000
    # Numeric weekdays are rejected: APScheduler 3 counts from Monday, cron from
    # Sunday, so the same number would silently run on a different day.
    DAY_OF_WEEK_PATTERN: re.Pattern[str] = re.compile(
        r"\*|{0}(-{0})?(,{0}(-{0})?)*".format("(mon|tue|wed|thu|fri|sat|sun)"),
        re.IGNORECASE,
    )

    # endregion Constants

    # region Properties

    @property
    def is_running(self) -> bool:
        return self._scheduler is not None

    # endregion Properties

    # region Constructor & Special Methods

    def __init__(
        self,
        provider_job_definition: ProviderJobDefinitionProtocol,
        recorder_job_execution: RecorderJobExecutionProtocol,
        provider_api_auth: ProviderApiAuthProtocol | None = None,
        *,
        int_max_workers: int = 10,
        int_misfire_grace_seconds: int = 300,
    ) -> None:
        self._provider_job_definition: ProviderJobDefinitionProtocol = (
            provider_job_definition
        )
        self._recorder_job_execution: RecorderJobExecutionProtocol = (
            recorder_job_execution
        )
        self._provider_api_auth: ProviderApiAuthProtocol | None = provider_api_auth
        self._int_max_workers: int = int_max_workers
        self._int_misfire_grace_seconds: int = int_misfire_grace_seconds
        self._dic_job_registry: dict[str, JobBase] = {}
        self._scheduler: BackgroundScheduler | None = None

    # endregion Constructor & Special Methods

    # region Public Methods

    def register(self, str_job_key: str, job_instance: JobBase) -> None:
        """Bind a job key to the object that runs it; each key binds once."""
        if not str_job_key.strip():
            raise ValueError("A job key is required.")
        if str_job_key in self._dic_job_registry:
            raise ValueError(f"Job '{str_job_key}' is already registered.")
        self._dic_job_registry[str_job_key] = job_instance

    def start(self) -> None:
        """Validate every enabled job, then begin scheduling.

        Any invalid job raises ValueError before records are touched or anything
        is scheduled. Definition changes take effect at the next start.
        """
        if self._scheduler is not None:
            raise ValueError("The job scheduler is already running.")
        _scheduler: BackgroundScheduler = BackgroundScheduler(
            timezone=UTC,
            executors={
                "default": JobScheduler._ScheduleTimeExecutor(self._int_max_workers)
            },
        )
        _set_str_job_keys: set[str] = set()
        _vmjb_definition: VmjbDefinition
        for _vmjb_definition in self._provider_job_definition.list_enabled_jobs():
            _str_job_key: str = _vmjb_definition.job_key
            if _str_job_key in _set_str_job_keys:
                raise ValueError(f"Job '{_str_job_key}' is defined more than once.")
            _set_str_job_keys.add(_str_job_key)
            _job_instance: JobBase = self._resolve_job(_vmjb_definition)
            if _vmjb_definition.cron_expression is None:
                self._logger.info("Job has no schedule key=%s", _str_job_key)
                continue
            try:
                _trigger: CronTrigger = self._build_cron_trigger(
                    _vmjb_definition.cron_expression, _vmjb_definition.time_zone or ""
                )
            except ValueError as _exc_value:
                raise ValueError(f"Job '{_str_job_key}': {_exc_value}") from _exc_value
            _scheduler.add_job(
                self._run_scheduled,
                trigger=_trigger,
                args=(_vmjb_definition, _job_instance),
                id=_str_job_key,
                name=_str_job_key,
                max_instances=1,
                coalesce=True,
                misfire_grace_time=self._int_misfire_grace_seconds,
            )

        _int_interrupt_count: int = self._recorder_job_execution.interrupt_stale(
            datetime.now(UTC)
        )
        if _int_interrupt_count > 0:
            self._logger.warning(
                "Marked stale job executions as interrupted rows=%d",
                _int_interrupt_count,
            )
        _scheduler.start()
        self._scheduler = _scheduler
        self._logger.info(
            "Job scheduler started enabled=%d scheduled=%d",
            len(_set_str_job_keys),
            len(_scheduler.get_jobs()),
        )

    def shutdown(self, *, bol_wait: bool = True) -> None:
        """Stop scheduling, by default after running jobs finish.

        Does nothing when the scheduler is not running.
        """
        if self._scheduler is None:
            return
        self._scheduler.shutdown(wait=bol_wait)
        self._scheduler = None
        self._logger.info("Job scheduler stopped")

    def run_now(self, str_job_key: str) -> VmjbExecutionResult:
        """Run one job in the calling thread and return its recorded result.

        A disabled job may also be run this way. The run is independent of the
        schedule and can overlap a scheduled execution of the same job.
        """
        _vmjb_definition: VmjbDefinition | None = self._provider_job_definition.get_job(
            str_job_key
        )
        if _vmjb_definition is None:
            raise ValueError(f"Job '{str_job_key}' does not exist.")
        return self._execute(
            _vmjb_definition,
            self._resolve_job(_vmjb_definition),
            EnumJobTriggerType.MANUAL,
            None,
        )

    # endregion Public Methods

    # region Internal Methods

    def _resolve_job(self, vmjb_definition: VmjbDefinition) -> JobBase:
        """Return the registered job after matching it with its definition.

        Every job is registered explicitly, including API jobs that need no
        custom behavior.
        """
        _str_job_key: str = vmjb_definition.job_key
        _job_instance: JobBase | None = self._dic_job_registry.get(_str_job_key)
        if _job_instance is None:
            raise ValueError(f"Job '{_str_job_key}' is not registered.")
        _typ_expected: type[JobBase] = (
            JobApiBase
            if vmjb_definition.execution_type is EnumJobExecutionType.API
            else JobServiceBase
        )
        _bol_is_matching: bool = isinstance(_job_instance, _typ_expected)
        if not _bol_is_matching:
            raise ValueError(
                f"Job '{_str_job_key}' has execution type "
                f"{vmjb_definition.execution_type.value} but is registered as "
                f"{type(_job_instance).__name__}, not a {_typ_expected.__name__}."
            )
        if isinstance(_job_instance, JobApiBase):
            try:
                _job_instance.validate_api_url(vmjb_definition.api_url)
            except ValueError as _exc_value:
                raise ValueError(f"Job '{_str_job_key}': {_exc_value}") from _exc_value
        return _job_instance

    @classmethod
    def _build_cron_trigger(cls, str_cron: str, str_time_zone: str) -> CronTrigger:
        """Convert a five-field cron expression in an IANA time zone."""
        _lst_str_fields: list[str] = str_cron.split()
        if len(_lst_str_fields) != 5:
            raise ValueError(f"Cron '{str_cron}' must have exactly five fields.")
        if cls.DAY_OF_WEEK_PATTERN.fullmatch(_lst_str_fields[4]) is None:
            raise ValueError(
                f"Cron '{str_cron}' must use * or English weekdays (mon-sun); "
                "numeric weekdays are not supported."
            )
        try:
            _zinfo_schedule: ZoneInfo = ZoneInfo(str_time_zone)
        except (KeyError, ValueError, OSError) as _exc_zone:
            raise ValueError(
                f"Time zone '{str_time_zone}' is not a valid IANA key."
            ) from _exc_zone
        try:
            return CronTrigger.from_crontab(str_cron, timezone=_zinfo_schedule)
        except ValueError as _exc_value:
            raise ValueError(
                f"Cron '{str_cron}' is invalid: {_exc_value}"
            ) from _exc_value

    def _run_scheduled(
        self,
        vmjb_definition: VmjbDefinition,
        job_instance: JobBase,
        dt_schedule_at: datetime | None = None,
    ) -> None:
        """Run one job on a worker thread; the executor appends its planned time.

        The default only satisfies the argument check of add_job(); _execute()
        rejects a scheduled run without a time.
        """
        self._execute(
            vmjb_definition,
            job_instance,
            EnumJobTriggerType.SCHEDULED,
            dt_schedule_at,
        )

    def _execute(
        self,
        vmjb_definition: VmjbDefinition,
        job_instance: JobBase,
        enm_trigger_type: EnumJobTriggerType,
        dt_schedule_at: datetime | None,
    ) -> VmjbExecutionResult:
        """Record the start, run the job and record its outcome."""
        if (enm_trigger_type is EnumJobTriggerType.MANUAL) != (dt_schedule_at is None):
            raise ValueError(
                "Only a scheduled execution has a schedule time, and it requires one."
            )
        _str_job_key: str = vmjb_definition.job_key
        _dt_start_at: datetime = datetime.now(UTC)
        _int_execution_id: int = self._recorder_job_execution.start(
            _str_job_key, enm_trigger_type, dt_schedule_at, _dt_start_at
        )
        self._logger.info(
            "Job execution started execution_id=%d key=%s trigger=%s",
            _int_execution_id,
            _str_job_key,
            enm_trigger_type.value,
        )
        _vmjb_result: VmjbExecutionResult
        try:
            _vmjb_result = self._sanitize_result(
                job_instance,
                self._invoke_job(
                    vmjb_definition,
                    job_instance,
                    VmjbExecutionContext(
                        execution_id=_int_execution_id,
                        job_key=_str_job_key,
                        trigger_type=enm_trigger_type,
                        schedule_at=dt_schedule_at,
                        start_at=_dt_start_at,
                    ),
                ),
            )
        except Exception as _exc_error:
            self._logger.exception(
                "Job execution raised an exception execution_id=%d key=%s error=%s",
                _int_execution_id,
                _str_job_key,
                type(_exc_error).__name__,
            )
            _vmjb_result = self._create_failed_result(job_instance, _exc_error)

        # The wall clock may step back; a finish never precedes its start.
        _dt_finish_at: datetime = max(datetime.now(UTC), _dt_start_at)
        try:
            self._recorder_job_execution.finish(
                _int_execution_id, _vmjb_result, _dt_finish_at
            )
        except Exception:
            self._logger.critical(
                "Job outcome was not recorded execution_id=%d key=%s status=%s",
                _int_execution_id,
                _str_job_key,
                _vmjb_result.status.value,
            )
            raise
        self._logger.log(
            self._get_finish_level(_vmjb_result.status),
            "Job execution finished execution_id=%d key=%s status=%s elapsed_ms=%d",
            _int_execution_id,
            _str_job_key,
            _vmjb_result.status.value,
            (_dt_finish_at - _dt_start_at).total_seconds() * 1000,
        )
        return _vmjb_result

    def _invoke_job(
        self,
        vmjb_definition: VmjbDefinition,
        job_instance: JobBase,
        vmjb_context: VmjbExecutionContext,
    ) -> VmjbExecutionResult:
        """Run the job, giving an API job its URL and fresh credentials."""
        if not isinstance(job_instance, JobApiBase):
            return job_instance.execute(vmjb_context)
        return job_instance.execute(
            vmjb_context,
            str_api_url=vmjb_definition.api_url,
            dic_headers=(
                self._provider_api_auth.get_headers()
                if self._provider_api_auth is not None
                else None
            ),
        )

    def _sanitize_result(
        self, job_instance: JobBase, vmjb_result: VmjbExecutionResult
    ) -> VmjbExecutionResult:
        """Require a final status, mask stored text and bound the summary."""
        if vmjb_result.status in (
            EnumJobExecutionStatus.PENDING,
            EnumJobExecutionStatus.RUNNING,
        ):
            raise ValueError(
                f"A job must return a final status, not {vmjb_result.status.value}."
            )
        return VmjbExecutionResult(
            status=vmjb_result.status,
            response=(
                None
                if vmjb_result.response is None
                else job_instance.mask_sensitive_text(vmjb_result.response)
            ),
            result_summary=(
                None
                if vmjb_result.result_summary is None
                else self._truncate_summary(
                    job_instance.mask_sensitive_text(vmjb_result.result_summary)
                )
            ),
        )

    def _create_failed_result(
        self, job_instance: JobBase, exc_error: Exception
    ) -> VmjbExecutionResult:
        """Summarize an exception; keep only its type if masking fails."""
        _str_summary: str = type(exc_error).__name__
        try:
            _str_message: str = str(exc_error)
            if _str_message:
                _str_summary = job_instance.mask_sensitive_text(
                    f"{_str_summary}: {_str_message}"
                )
        except Exception:
            self._logger.exception("Job exception message could not be masked")
        return VmjbExecutionResult(
            status=EnumJobExecutionStatus.FAILED,
            result_summary=self._truncate_summary(_str_summary),
        )

    @classmethod
    def _truncate_summary(cls, str_summary: str) -> str:
        """Limit the summary to the length of its database column."""
        if len(str_summary) <= cls.MAX_SUMMARY_LENGTH:
            return str_summary
        return f"{str_summary[: cls.MAX_SUMMARY_LENGTH - 3]}..."

    @staticmethod
    def _get_finish_level(enm_status: EnumJobExecutionStatus) -> int:
        """Raise the log level of an execution that did not succeed."""
        return INFO if enm_status is EnumJobExecutionStatus.SUCCEEDED else WARNING

    # endregion Internal Methods

    # region Nested Classes

    @dataclass(frozen=True, slots=True, kw_only=True)
    class _JobRun:
        """Carry what APScheduler's run_job() reads from a job, for one run."""

        # region Properties

        id: str
        func: Callable[..., None]
        args: tuple[object, ...]
        kwargs: dict[str, object]
        misfire_grace_time: int | None
        _jobstore_alias: str

        # endregion Properties

        # region Constructor & Special Methods

        def __str__(self) -> str:
            """Name the job in APScheduler's log without its arguments."""
            return self.id

        # endregion Constructor & Special Methods

    class _ScheduleTimeExecutor(ThreadPoolExecutor):
        """Pass the planned time, which APScheduler does not give to jobs."""

        # region Internal Methods

        def _do_submit_job(self, job: Job, run_times: list[datetime]) -> None:
            """Submit a per-run copy with the planned UTC time as last argument.

            The time travels with the submitted run, so nothing is kept on the
            executor or the shared job. Coalescing leaves a single planned time.
            """
            super()._do_submit_job(
                JobScheduler._JobRun(
                    id=job.id,
                    func=job.func,
                    args=(*job.args, to_utc_aware(run_times[-1])),
                    kwargs=job.kwargs,
                    misfire_grace_time=job.misfire_grace_time,
                    _jobstore_alias=job._jobstore_alias,
                ),
                run_times,
            )

        # endregion Internal Methods

    # endregion Nested Classes
