"""Offline unit tests for the service job base."""

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

import pytest

from framework_common.enums.job.enum_job_execution_status import (
    EnumJobExecutionStatus,
)
from framework_common.enums.job.enum_job_trigger_type import EnumJobTriggerType
from framework_job.viewmodels.vmjb_execution import (
    VmjbExecutionContext,
    VmjbExecutionResult,
)
from framework_test.support.fakes.job.fake_job_service import FakeJobService

# region Constants

CONTEXT: VmjbExecutionContext = VmjbExecutionContext(
    execution_id=101,
    job_key="sync",
    trigger_type=EnumJobTriggerType.MANUAL,
    schedule_at=None,
    start_at=datetime(2026, 1, 2, tzinfo=UTC),
)

# endregion Constants

# region Test

# region execute


@pytest.mark.unit
@pytest.mark.parametrize(
    ("obj_result", "str_expected"),
    [
        (None, None),
        (True, "true"),
        (False, "false"),
        (0, "0"),
        ("安妮", '"安妮"'),
        ({"changed": [1, 2]}, '{"changed": [1, 2]}'),
        (date(2026, 1, 2), '"2026-01-02"'),
        (datetime(2026, 1, 2, tzinfo=UTC), '"2026-01-02T00:00:00+00:00"'),
        (Decimal("1.50"), '"1.50"'),
        (UUID(int=0), '"00000000-0000-0000-0000-000000000000"'),
        (EnumJobExecutionStatus.FAILED, '"Failed"'),
    ],
)
def test_execute_serializes_result(
    obj_result: object, str_expected: str | None
) -> None:
    """Store JSON text, keeping falsy values distinct from no result."""
    _vmjb_result: VmjbExecutionResult = FakeJobService(obj_result).execute(CONTEXT)

    assert _vmjb_result.response == str_expected


@pytest.mark.unit
@pytest.mark.parametrize("obj_result", [object(), float("nan")])
def test_execute_keeps_status_when_result_is_not_serializable(
    obj_result: object,
) -> None:
    """Leave the response empty without failing work that already completed."""
    _vmjb_result: VmjbExecutionResult = FakeJobService(obj_result).execute(CONTEXT)

    assert _vmjb_result.status is EnumJobExecutionStatus.SUCCEEDED
    assert _vmjb_result.response is None


@pytest.mark.unit
def test_execute_uses_status_of_subclass() -> None:
    """Let the subclass decide that a returned value is a failure."""
    _vmjb_result: VmjbExecutionResult = FakeJobService(
        False, enm_status=EnumJobExecutionStatus.FAILED
    ).execute(CONTEXT)

    assert _vmjb_result.status is EnumJobExecutionStatus.FAILED
    assert _vmjb_result.response == "false"


@pytest.mark.unit
def test_execute_propagates_service_exception() -> None:
    """Leave exceptions to the scheduler, which records them."""
    with pytest.raises(KeyError):
        FakeJobService(exc_error=KeyError("x")).execute(CONTEXT)


# endregion execute

# endregion Test
