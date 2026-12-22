"""Contract for reading job definitions from the application."""

from typing import Protocol

from framework_job.viewmodels.vmjb_definition import VmjbDefinition


class ProviderJobDefinitionProtocol(Protocol):
    """Read job definitions, for example from a database table."""

    # region Public Methods

    def list_enabled_jobs(self) -> list[VmjbDefinition]:
        """Return every enabled job; read once each time the scheduler starts."""
        ...

    def get_job(self, str_job_key: str) -> VmjbDefinition | None:
        """Return one job, enabled or not, or ``None`` when it does not exist."""
        ...

    # endregion Public Methods
