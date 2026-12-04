"""Shared foundation for lightweight API controllers."""

from fastapi.params import Depends as DependsParam

from framework_common.enums.enum_access_level import EnumAccessLevel
from framework_fastapi.controllers.dependencies.dependency_access_level import (
    AccessLevelGuard,
)
from framework_utility.log.logger_mixin import LoggerMixin


class ControllerBase(LoggerMixin):
    """Base for lightweight controllers that route requests to API models.

    The access-level guard is optional while applications migrate; it becomes
    required once every consuming application passes one.
    """

    # region Constructor & Special Methods

    def __init__(self, grd_access: AccessLevelGuard | None = None) -> None:
        self._grd_access: AccessLevelGuard | None = grd_access

    # endregion Constructor & Special Methods

    # region Internal Methods

    def _require_access(self, enm_access_level: EnumAccessLevel) -> DependsParam:
        """Return the route dependency that admits enm_access_level or above."""
        if self._grd_access is None:
            raise RuntimeError(
                f"{type(self).__name__} needs an AccessLevelGuard to declare access levels."
            )
        return self._grd_access.require(enm_access_level)

    # endregion Internal Methods
