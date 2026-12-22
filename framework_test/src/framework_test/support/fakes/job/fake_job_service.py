"""Configurable service job for scheduler and base class tests."""

from framework_common.enums.job.enum_job_execution_status import (
    EnumJobExecutionStatus,
)
from framework_job.jobs.job_service_base import JobServiceBase
from framework_job.viewmodels.vmjb_execution import (
    VmjbExecutionContext,
    VmjbExecutionResult,
)


class FakeJobService(JobServiceBase[object]):
    """Return a fixed value or raise, mask one secret and record contexts."""

    # region Constants

    SECRET: str = "secret-value"

    # endregion Constants

    # region Properties

    @property
    def contexts(self) -> list[VmjbExecutionContext]:
        """Return the context of every execution in call order."""
        return self._lst_vmjb_contexts

    # endregion Properties

    # region Constructor & Special Methods

    def __init__(
        self,
        obj_result: object = None,
        *,
        exc_error: Exception | None = None,
        enm_status: EnumJobExecutionStatus = EnumJobExecutionStatus.SUCCEEDED,
        str_summary: str | None = None,
    ) -> None:
        self._obj_result: object = obj_result
        self._exc_error: Exception | None = exc_error
        self._enm_status: EnumJobExecutionStatus = enm_status
        self._str_summary: str | None = str_summary
        self._lst_vmjb_contexts: list[VmjbExecutionContext] = []

    # endregion Constructor & Special Methods

    # region Public Methods

    def mask_sensitive_text(self, str_text: str) -> str:
        """Replace the known secret."""
        return str_text.replace(self.SECRET, "***")

    # endregion Public Methods

    # region Internal Methods

    def _execute_service(self, vmjb_context: VmjbExecutionContext) -> object:
        self._lst_vmjb_contexts.append(vmjb_context)
        if self._exc_error is not None:
            raise self._exc_error
        return self._obj_result

    def _evaluate_result(
        self,
        vmjb_context: VmjbExecutionContext,
        result: object,
        str_response: str | None,
    ) -> VmjbExecutionResult:
        return VmjbExecutionResult(
            status=self._enm_status,
            response=str_response,
            result_summary=self._str_summary,
        )

    # endregion Internal Methods
