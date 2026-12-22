"""Shared contract for every executable job."""

from abc import ABC, abstractmethod

from framework_job.viewmodels.vmjb_execution import (
    VmjbExecutionContext,
    VmjbExecutionResult,
)
from framework_utility.log.logger_mixin import LoggerMixin


class JobBase(LoggerMixin, ABC):
    """Run one job and report its outcome.

    One instance serves every execution, possibly from several threads at once,
    so keep per-execution state out of instance fields.
    """

    # region Public Methods

    @abstractmethod
    def execute(self, vmjb_context: VmjbExecutionContext) -> VmjbExecutionResult:
        """Run the job; an unexpected exception is recorded as a failure."""

    def mask_sensitive_text(self, str_text: str) -> str:
        """Return text that is safe to store; override to remove secrets.

        The scheduler applies this to every response and summary, including
        exception messages, before recording them. The default keeps the text.
        """
        return str_text

    # endregion Public Methods
