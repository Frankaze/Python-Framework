"""Base for jobs that call an application service directly."""

import json
from abc import abstractmethod
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
from uuid import UUID

from framework_job.jobs.job_base import JobBase
from framework_job.viewmodels.vmjb_execution import (
    VmjbExecutionContext,
    VmjbExecutionResult,
)


class JobServiceBase[TResult](JobBase):
    """Run a service operation and judge the job by its return value.

    Subclasses own both the call and the judgement, because the same value can
    mean different things: False may be a failure or simply no new data. An
    exception leaves the response empty and is recorded by the scheduler.
    """

    # region Public Methods

    def execute(self, vmjb_context: VmjbExecutionContext) -> VmjbExecutionResult:
        """Run the service, serialize its result and judge the outcome."""
        _result: TResult = self._execute_service(vmjb_context)
        return self._evaluate_result(
            vmjb_context, _result, self._serialize_result(vmjb_context, _result)
        )

    # endregion Public Methods

    # region Internal Methods

    @abstractmethod
    def _execute_service(self, vmjb_context: VmjbExecutionContext) -> TResult:
        """Call the service and return only data that may be stored."""

    @abstractmethod
    def _evaluate_result(
        self,
        vmjb_context: VmjbExecutionContext,
        result: TResult,
        str_response: str | None,
    ) -> VmjbExecutionResult:
        """Judge the result; pass str_response on to keep it in the record."""

    def _serialize_result(
        self, vmjb_context: VmjbExecutionContext, result: TResult
    ) -> str | None:
        """Return the result as JSON text, or None when nothing was returned.

        The work is already done here, so an unserializable result is logged and
        left out of the record instead of turning the execution into a failure.
        """
        if result is None:
            return None
        try:
            return json.dumps(
                result,
                ensure_ascii=False,
                allow_nan=False,
                default=self._serialize_value,
            )
        except (TypeError, ValueError):
            self._logger.exception(
                "Job result is not serializable execution_id=%d key=%s",
                vmjb_context.execution_id,
                vmjb_context.job_key,
            )
            return None

    @staticmethod
    def _serialize_value(obj_value: object) -> object:
        """Convert common value types that json does not support."""
        if isinstance(obj_value, Enum):
            return obj_value.value
        if isinstance(obj_value, date | datetime | time):
            return obj_value.isoformat()
        if isinstance(obj_value, Decimal | UUID):
            return str(obj_value)
        raise TypeError(f"Unsupported job result type: {type(obj_value).__name__}")

    # endregion Internal Methods
