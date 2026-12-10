"""Report records whose dataset type differs from the expected one."""

from framework_common.enums.training.enum_training_data_type import (
    EnumTrainingDataType,
)
from framework_common.errors.error_base import ErrorBase


class DatasetDataTypeMismatchError(ErrorBase):
    """Carry the expected and actual dataset types without user-facing text."""

    # region Properties

    @property
    def expected_data_type(self) -> EnumTrainingDataType:
        return self._enm_expected_data_type

    @property
    def actual_data_type(self) -> EnumTrainingDataType:
        return self._enm_actual_data_type

    # endregion Properties

    # region Constructor & Special Methods

    def __init__(
        self,
        enm_expected_data_type: EnumTrainingDataType,
        enm_actual_data_type: EnumTrainingDataType,
    ) -> None:
        super().__init__()
        self._enm_expected_data_type: EnumTrainingDataType = enm_expected_data_type
        self._enm_actual_data_type: EnumTrainingDataType = enm_actual_data_type

    # endregion Constructor & Special Methods
