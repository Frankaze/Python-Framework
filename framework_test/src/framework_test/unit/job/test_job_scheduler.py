"""Offline unit tests for job registration, scheduling and recording."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from time import monotonic, sleep

import pytest
from apscheduler.executors.pool import ThreadPoolExecutor
from apscheduler.job import Job
from apscheduler.triggers.cron import CronTrigger

from framework_common.enums.enum_job_execution_type import EnumJobExecutionType
from framework_common.enums.job.enum_job_execution_status import (
    EnumJobExecutionStatus,
)
from framework_common.enums.job.enum_job_trigger_type import EnumJobTriggerType
from framework_job.job_scheduler import JobScheduler
from framework_job.jobs.job_api_base import JobApiBase
from framework_job.jobs.job_base import JobBase
from framework_job.viewmodels.vmjb_definition import VmjbDefinition
from framework_job.viewmodels.vmjb_execution import VmjbExecutionResult
from framework_test.support.fakes.job.fake_job_service import FakeJobService
from framework_test.support.fakes.job.fake_provider_api_auth import (
    FakeProviderApiAuth,
)
from framework_test.support.fakes.job.fake_provider_job_definition import (
    FakeProviderJobDefinition,
)
from framework_test.support.fakes.job.fake_recorder_job_execution import (
    FakeJobExecution,
    FakeRecorderJobExecution,
)
from framework_test.support.fakes.source.fake_url_opener import FakeOpener

# region Constants

JOB_KEY: str = "sync"
API_URL: str = "http://api.test/item/crawl"
# A leap day keeps started schedulers from firing during a test.
RARE_CRON: str = "0 0 29 2 *"

# endregion Constants

# region Public Methods


@pytest.fixture
def fake_recorder() -> FakeRecorderJobExecution:
    """Provide an empty in-memory recorder."""
    return FakeRecorderJobExecution()


@pytest.fixture
def lst_schedulers() -> Iterator[list[JobScheduler]]:
    """Collect started schedulers and stop them after the test."""
    _lst_schedulers: list[JobScheduler] = []
    yield _lst_schedulers
    _scheduler: JobScheduler
    for _scheduler in _lst_schedulers:
        _scheduler.shutdown()


# endregion Public Methods

# region Internal Methods


def _create_definition(
    enm_type: EnumJobExecutionType = EnumJobExecutionType.SERVICE,
    *,
    str_api_url: str | None = None,
    str_cron: str | None = RARE_CRON,
    str_time_zone: str | None = "Asia/Taipei",
    bol_is_enabled: bool = True,
) -> VmjbDefinition:
    """Build a definition for the single job key used by these tests."""
    return VmjbDefinition(
        job_key=JOB_KEY,
        execution_type=enm_type,
        api_url=str_api_url,
        cron_expression=str_cron,
        time_zone=str_time_zone,
        is_enabled=bol_is_enabled,
    )


def _create_scheduler(
    fake_recorder: FakeRecorderJobExecution,
    job_instance: JobBase | None,
    *tpl_vmjb_definitions: VmjbDefinition,
    fake_auth: FakeProviderApiAuth | None = None,
) -> JobScheduler:
    """Create a scheduler and register the job when one is given."""
    _scheduler: JobScheduler = JobScheduler(
        FakeProviderJobDefinition(*tpl_vmjb_definitions), fake_recorder, fake_auth
    )
    if job_instance is not None:
        _scheduler.register(JOB_KEY, job_instance)
    return _scheduler


def _wait_until_idle(scheduler: JobScheduler) -> None:
    """Wait for APScheduler to release the finished run (max_instances=1)."""
    _flt_deadline: float = monotonic() + 5
    # A run that ends during its own submission leaves a zero count behind.
    while any(scheduler._scheduler._lookup_executor("default")._instances.values()):
        assert monotonic() < _flt_deadline
        sleep(0.01)


# endregion Internal Methods

# region Test

# region register


@pytest.mark.unit
def test_register_rejects_blank_and_duplicate_keys(
    fake_recorder: FakeRecorderJobExecution,
) -> None:
    """Never replace a registered job silently."""
    _scheduler: JobScheduler = _create_scheduler(fake_recorder, FakeJobService())

    with pytest.raises(ValueError):
        _scheduler.register(" ", FakeJobService())
    with pytest.raises(ValueError):
        _scheduler.register(JOB_KEY, FakeJobService())


# endregion register

# region start


@pytest.mark.unit
def test_start_schedules_enabled_jobs(
    fake_recorder: FakeRecorderJobExecution, lst_schedulers: list[JobScheduler]
) -> None:
    """Interrupt stale records, then schedule with the protective options."""
    _scheduler: JobScheduler = _create_scheduler(
        fake_recorder, FakeJobService(), _create_definition()
    )
    assert not _scheduler.is_running
    lst_schedulers.append(_scheduler)

    _scheduler.start()

    assert _scheduler.is_running
    assert fake_recorder.interrupt_at[0].tzinfo is UTC
    _job: Job = _scheduler._scheduler.get_job(JOB_KEY)
    assert _job.max_instances == 1
    assert _job.coalesce is True
    assert _job.misfire_grace_time == 300
    assert str(_job.trigger.timezone) == "Asia/Taipei"
    assert fake_recorder.executions == {}


@pytest.mark.unit
def test_start_skips_disabled_and_unscheduled_jobs(
    fake_recorder: FakeRecorderJobExecution, lst_schedulers: list[JobScheduler]
) -> None:
    """Leave a disabled job unchecked and a job without cron unscheduled."""
    _vmjb_definition: VmjbDefinition
    for _vmjb_definition, _job_instance in (
        (_create_definition(bol_is_enabled=False), None),
        (_create_definition(str_cron=None, str_time_zone=None), FakeJobService()),
    ):
        _scheduler: JobScheduler = _create_scheduler(
            fake_recorder, _job_instance, _vmjb_definition
        )
        lst_schedulers.append(_scheduler)
        _scheduler.start()
        assert _scheduler._scheduler.get_jobs() == []


@pytest.mark.unit
@pytest.mark.parametrize(
    ("job_instance", "tpl_vmjb_definitions", "str_expected"),
    [
        (None, (_create_definition(),), "not registered"),
        (JobApiBase(), (_create_definition(),), "execution type Service"),
        (
            FakeJobService(),
            (_create_definition(EnumJobExecutionType.API, str_api_url=API_URL),),
            "execution type Api",
        ),
        (JobApiBase(), (_create_definition(EnumJobExecutionType.API),), "api_url"),
        (FakeJobService(), (_create_definition(),) * 2, "more than once"),
        (FakeJobService(), (_create_definition(str_cron="0 0 * * 1"),), "weekdays"),
        (FakeJobService(), (_create_definition(str_time_zone=None),), "IANA"),
    ],
)
def test_start_rejects_invalid_job_before_any_side_effect(
    fake_recorder: FakeRecorderJobExecution,
    job_instance: JobBase | None,
    tpl_vmjb_definitions: tuple[VmjbDefinition, ...],
    str_expected: str,
) -> None:
    """Fail startup with the job key, keeping existing records untouched."""
    _scheduler: JobScheduler = _create_scheduler(
        fake_recorder, job_instance, *tpl_vmjb_definitions
    )

    with pytest.raises(ValueError, match=f"{JOB_KEY}.*{str_expected}"):
        _scheduler.start()

    assert not _scheduler.is_running
    assert fake_recorder.interrupt_at == []


@pytest.mark.unit
def test_start_records_scheduled_execution(
    fake_recorder: FakeRecorderJobExecution, lst_schedulers: list[JobScheduler]
) -> None:
    """Give a triggered job its planned UTC time instead of the start time."""
    _fake_job_service: FakeJobService = FakeJobService(True)
    _scheduler: JobScheduler = _create_scheduler(
        fake_recorder, _fake_job_service, _create_definition()
    )
    lst_schedulers.append(_scheduler)
    _scheduler.start()
    _dt_schedule_at: datetime = datetime.now(UTC) - timedelta(seconds=5)

    _scheduler._scheduler.modify_job(JOB_KEY, next_run_time=_dt_schedule_at)

    assert fake_recorder.finished.wait(5)
    _fake_execution: FakeJobExecution = fake_recorder.executions[101]
    assert _fake_execution.trigger_type is EnumJobTriggerType.SCHEDULED
    assert _fake_execution.schedule_at == _dt_schedule_at
    assert _fake_execution.schedule_at.tzinfo is UTC
    assert _fake_execution.start_at > _dt_schedule_at
    assert _fake_execution.result.status is EnumJobExecutionStatus.SUCCEEDED
    assert _fake_job_service.contexts[0].schedule_at == _dt_schedule_at


@pytest.mark.unit
def test_start_passes_each_run_its_own_schedule_time(
    fake_recorder: FakeRecorderJobExecution, lst_schedulers: list[JobScheduler]
) -> None:
    """Keep no planned time on the executor or the shared job between runs."""
    _scheduler: JobScheduler = _create_scheduler(
        fake_recorder, FakeJobService(), _create_definition()
    )
    lst_schedulers.append(_scheduler)
    _scheduler.start()
    _job: Job = _scheduler._scheduler.get_job(JOB_KEY)
    _tpl_args: tuple[object, ...] = _job.args
    _dt_now: datetime = datetime.now(UTC)
    _lst_dt_schedule_at: list[datetime] = [
        _dt_now - timedelta(seconds=20),
        _dt_now - timedelta(seconds=10),
    ]

    _dt_schedule_at: datetime
    for _dt_schedule_at in _lst_dt_schedule_at:
        fake_recorder.finished.clear()
        _scheduler._scheduler.modify_job(JOB_KEY, next_run_time=_dt_schedule_at)
        assert fake_recorder.finished.wait(5)
        _wait_until_idle(_scheduler)

    _fake_execution: FakeJobExecution
    assert [
        _fake_execution.schedule_at
        for _fake_execution in fake_recorder.executions.values()
    ] == _lst_dt_schedule_at
    assert _job.args == _tpl_args
    _executor_stock: ThreadPoolExecutor = ThreadPoolExecutor(1)
    _executor_stock.start(_scheduler._scheduler, "stock")
    _executor_stock.shutdown()
    assert vars(_scheduler._scheduler._lookup_executor("default")).keys() == (
        vars(_executor_stock).keys()
    )


@pytest.mark.unit
def test_start_can_repeat_only_after_shutdown(
    fake_recorder: FakeRecorderJobExecution, lst_schedulers: list[JobScheduler]
) -> None:
    """Reject a second start and allow a restart; shutdown is repeatable."""
    _scheduler: JobScheduler = _create_scheduler(fake_recorder, None)
    lst_schedulers.append(_scheduler)
    _scheduler.shutdown()
    _scheduler.start()
    with pytest.raises(ValueError):
        _scheduler.start()

    _scheduler.shutdown()
    assert not _scheduler.is_running
    _scheduler.start()

    assert _scheduler.is_running


# endregion start

# region run_now


@pytest.mark.unit
@pytest.mark.parametrize("bol_is_enabled", [True, False])
def test_run_now_records_manual_execution(
    fake_recorder: FakeRecorderJobExecution, bol_is_enabled: bool
) -> None:
    """Run in the calling thread without starting the scheduler."""
    _fake_job_service: FakeJobService = FakeJobService({"n": 1}, str_summary="done")
    _scheduler: JobScheduler = _create_scheduler(
        fake_recorder,
        _fake_job_service,
        _create_definition(bol_is_enabled=bol_is_enabled),
    )

    _vmjb_result: VmjbExecutionResult = _scheduler.run_now(JOB_KEY)

    assert _vmjb_result == VmjbExecutionResult(
        status=EnumJobExecutionStatus.SUCCEEDED,
        response='{"n": 1}',
        result_summary="done",
    )
    _fake_execution: FakeJobExecution = fake_recorder.executions[101]
    assert _fake_execution.result == _vmjb_result
    assert _fake_execution.trigger_type is EnumJobTriggerType.MANUAL
    assert _fake_execution.schedule_at is None
    assert _fake_execution.finish_at >= _fake_execution.start_at
    assert _fake_job_service.contexts[0].execution_id == 101
    assert not _scheduler.is_running
    assert fake_recorder.interrupt_at == []


@pytest.mark.unit
def test_run_now_records_exception_as_failed(
    fake_recorder: FakeRecorderJobExecution, caplog: pytest.LogCaptureFixture
) -> None:
    """Mask and bound the summary, and log the traceback with the record ID."""
    _scheduler: JobScheduler = _create_scheduler(
        fake_recorder,
        FakeJobService(
            exc_error=RuntimeError(f"{FakeJobService.SECRET} " + "x" * 2000)
        ),
        _create_definition(),
    )

    _vmjb_result: VmjbExecutionResult = _scheduler.run_now(JOB_KEY)

    assert fake_recorder.executions[101].result == _vmjb_result
    assert _vmjb_result.status is EnumJobExecutionStatus.FAILED
    assert _vmjb_result.response is None
    assert _vmjb_result.result_summary.startswith("RuntimeError: *** xxx")
    assert len(_vmjb_result.result_summary) == 1000
    assert any(
        _record.exc_info and "execution_id=101" in _record.getMessage()
        for _record in caplog.records
    )


@pytest.mark.unit
def test_run_now_masks_response_and_summary(
    fake_recorder: FakeRecorderJobExecution,
) -> None:
    """Remove secrets before anything reaches the recorder."""
    _scheduler: JobScheduler = _create_scheduler(
        fake_recorder,
        FakeJobService(FakeJobService.SECRET, str_summary=FakeJobService.SECRET),
        _create_definition(),
    )

    _scheduler.run_now(JOB_KEY)

    _vmjb_result: VmjbExecutionResult = fake_recorder.executions[101].result
    assert _vmjb_result.response == '"***"'
    assert _vmjb_result.result_summary == "***"


@pytest.mark.unit
def test_run_now_omits_message_when_masking_fails(
    fake_recorder: FakeRecorderJobExecution, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Store only the exception type rather than unmasked text."""

    def _raise(str_text: str) -> str:
        raise KeyError(str_text)

    _fake_job_service: FakeJobService = FakeJobService(FakeJobService.SECRET)
    monkeypatch.setattr(_fake_job_service, "mask_sensitive_text", _raise)

    _vmjb_result: VmjbExecutionResult = _create_scheduler(
        fake_recorder, _fake_job_service, _create_definition()
    ).run_now(JOB_KEY)

    assert _vmjb_result == VmjbExecutionResult(
        status=EnumJobExecutionStatus.FAILED, result_summary="KeyError"
    )


@pytest.mark.unit
def test_run_now_fails_on_unfinished_status(
    fake_recorder: FakeRecorderJobExecution,
) -> None:
    """Never finish a record with a status that means it is still running."""
    _scheduler: JobScheduler = _create_scheduler(
        fake_recorder,
        FakeJobService(enm_status=EnumJobExecutionStatus.RUNNING),
        _create_definition(),
    )

    assert _scheduler.run_now(JOB_KEY).status is EnumJobExecutionStatus.FAILED


@pytest.mark.unit
def test_run_now_raises_when_outcome_is_not_recorded() -> None:
    """Report a recorder failure instead of returning an unrecorded success."""
    _scheduler: JobScheduler = _create_scheduler(
        FakeRecorderJobExecution(ConnectionError()),
        FakeJobService(),
        _create_definition(),
    )

    with pytest.raises(ConnectionError):
        _scheduler.run_now(JOB_KEY)


@pytest.mark.unit
def test_run_now_gives_api_job_url_and_fresh_headers(
    fake_recorder: FakeRecorderJobExecution, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ask for credentials on every execution."""
    _job_api: JobApiBase = JobApiBase()
    _fake_opener: FakeOpener = FakeOpener(byt_body=b"ok")
    monkeypatch.setattr(_job_api, "_opener", _fake_opener)
    _scheduler: JobScheduler = _create_scheduler(
        fake_recorder,
        _job_api,
        _create_definition(EnumJobExecutionType.API, str_api_url=API_URL),
        fake_auth=FakeProviderApiAuth(),
    )

    _scheduler.run_now(JOB_KEY)
    _scheduler.run_now(JOB_KEY)

    assert [
        (_req.full_url, _req.get_header("Authorization"))
        for _req, _ in _fake_opener.requests
    ] == [(API_URL, "Bearer token-1"), (API_URL, "Bearer token-2")]
    assert fake_recorder.executions[102].result.response == "ok"


@pytest.mark.unit
def test_run_now_records_credential_failure(
    fake_recorder: FakeRecorderJobExecution,
) -> None:
    """Record a failed execution when credentials are unavailable."""
    _scheduler: JobScheduler = _create_scheduler(
        fake_recorder,
        JobApiBase(),
        _create_definition(EnumJobExecutionType.API, str_api_url=API_URL),
        fake_auth=FakeProviderApiAuth(LookupError("no token")),
    )

    assert _scheduler.run_now(JOB_KEY).result_summary == "LookupError: no token"


@pytest.mark.unit
def test_run_now_rejects_unknown_and_unregistered_jobs(
    fake_recorder: FakeRecorderJobExecution,
) -> None:
    """Create no record for a job that cannot run."""
    with pytest.raises(ValueError, match="does not exist"):
        _create_scheduler(fake_recorder, FakeJobService()).run_now(JOB_KEY)
    with pytest.raises(ValueError, match="not registered"):
        _create_scheduler(fake_recorder, None, _create_definition()).run_now(JOB_KEY)

    assert fake_recorder.executions == {}


# endregion run_now

# region _execute


@pytest.mark.unit
@pytest.mark.parametrize(
    ("enm_trigger_type", "dt_schedule_at"),
    [
        (EnumJobTriggerType.MANUAL, datetime(2026, 1, 2, tzinfo=UTC)),
        (EnumJobTriggerType.SCHEDULED, None),
    ],
)
def test_execute_rejects_mismatched_schedule_time(
    fake_recorder: FakeRecorderJobExecution,
    enm_trigger_type: EnumJobTriggerType,
    dt_schedule_at: datetime | None,
) -> None:
    """Allow a planned time only for scheduled executions."""
    _scheduler: JobScheduler = _create_scheduler(fake_recorder, None)

    with pytest.raises(ValueError):
        _scheduler._execute(
            _create_definition(), FakeJobService(), enm_trigger_type, dt_schedule_at
        )

    assert fake_recorder.executions == {}


# endregion _execute

# region _build_cron_trigger


@pytest.mark.unit
@pytest.mark.parametrize(
    ("str_day_of_week", "dt_expected"),
    [
        ("*", datetime(2026, 1, 1, 1, 30, tzinfo=UTC)),
        ("sun", datetime(2026, 1, 4, 1, 30, tzinfo=UTC)),
        ("MON", datetime(2026, 1, 5, 1, 30, tzinfo=UTC)),
        ("sat,sun", datetime(2026, 1, 3, 1, 30, tzinfo=UTC)),
        ("mon-wed", datetime(2026, 1, 5, 1, 30, tzinfo=UTC)),
    ],
)
def test_build_cron_trigger_uses_named_weekday_in_time_zone(
    str_day_of_week: str, dt_expected: datetime
) -> None:
    """Fire at 09:30 in Taipei on the named day; 2026-01-01 is a Thursday."""
    _trigger: CronTrigger = JobScheduler._build_cron_trigger(
        f"30 9 * * {str_day_of_week}", "Asia/Taipei"
    )

    assert (
        _trigger.get_next_fire_time(None, datetime(2026, 1, 1, tzinfo=UTC))
        == dt_expected
    )


@pytest.mark.unit
@pytest.mark.parametrize(
    "str_day_of_week",
    [*"01234567", "1-5", "mon,3", "*/2", "mon-5", "monday", "sun-mon"],
)
def test_build_cron_trigger_rejects_weekday(str_day_of_week: str) -> None:
    """Reject numbers, steps, unknown names and reversed ranges."""
    with pytest.raises(ValueError):
        JobScheduler._build_cron_trigger(f"0 0 * * {str_day_of_week}", "UTC")


@pytest.mark.unit
@pytest.mark.parametrize(
    ("str_cron", "str_time_zone"),
    [
        ("0 0 * *", "UTC"),
        ("0 0 0 * * *", "UTC"),
        ("60 0 * * *", "UTC"),
        ("0 0 * * *", ""),
        ("0 0 * * *", "Mars/Base"),
        ("0 0 * * *", "../UTC"),
        ("0 0 * * *", "UTC+8"),
    ],
)
def test_build_cron_trigger_rejects_invalid_cron_or_time_zone(
    str_cron: str, str_time_zone: str
) -> None:
    """Require five valid fields and an IANA key."""
    with pytest.raises(ValueError):
        JobScheduler._build_cron_trigger(str_cron, str_time_zone)


# endregion _build_cron_trigger

# endregion Test
