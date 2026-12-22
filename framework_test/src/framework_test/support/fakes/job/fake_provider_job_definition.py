"""In-memory fake for the job definition provider."""

from framework_job.viewmodels.vmjb_definition import VmjbDefinition


class FakeProviderJobDefinition:
    """Serve job definitions from a list."""

    # region Constructor & Special Methods

    def __init__(self, *tpl_vmjb_definitions: VmjbDefinition) -> None:
        self._tpl_vmjb_definitions: tuple[VmjbDefinition, ...] = tpl_vmjb_definitions

    # endregion Constructor & Special Methods

    # region Public Methods

    def list_enabled_jobs(self) -> list[VmjbDefinition]:
        """Return only the enabled definitions."""
        _vmjb: VmjbDefinition
        return [_vmjb for _vmjb in self._tpl_vmjb_definitions if _vmjb.is_enabled]

    def get_job(self, str_job_key: str) -> VmjbDefinition | None:
        """Return the first definition with the key, enabled or not."""
        _vmjb: VmjbDefinition
        for _vmjb in self._tpl_vmjb_definitions:
            if _vmjb.job_key == str_job_key:
                return _vmjb
        return None

    # endregion Public Methods
