"""Read training and machine settings from TOML files into validated configs."""

import math
import tomllib
from dataclasses import fields
from enum import Enum
from inspect import Parameter, signature
from pathlib import Path
from typing import get_args, get_origin

from framework_common.enums.training.enum_training_quantization import (
    EnumTrainingQuantization,
)
from framework_common.errors.standalones.validation.type_validation_error import (
    TypeValidationError,
)
from framework_common.errors.standalones.validation.value_validation_error import (
    ValueValidationNotAllowedError,
    ValueValidationRangeError,
    ValueValidationRequiredError,
)
from framework_training.shared.config.data_config import DataConfig
from framework_training.shared.config.machine_config import MachineConfig
from framework_training.shared.config.model_config import ModelConfig
from framework_training.shared.config.trainer_config import TrainerConfig
from framework_training.shared.config.training_config import TrainingConfig

TPL_ENM_DOUBLE_QUANTIZATION_SUPPORTED: tuple[EnumTrainingQuantization, ...] = (
    EnumTrainingQuantization.NF4,
    EnumTrainingQuantization.FP4,
)


def read_training_config(str_file_path: str) -> TrainingConfig:
    """Read training.toml with [model], [data] and [trainer] sections.

    Every field is required and unknown keys are rejected, so the file always
    shows the complete experiment. Raises the framework_common validation
    errors when a section or value is missing, mistyped or out of range.
    """
    _dic_sections: dict[str, object] = _read_toml(str_file_path)
    _dic_obj_fields: dict[str, Parameter] = dict(signature(TrainingConfig).parameters)
    _ensure_keys(_dic_sections, _dic_obj_fields)

    model_config: ModelConfig = _create_config(
        ModelConfig, _dic_obj_fields["model"], _dic_sections["model"]
    )
    data_config: DataConfig = _create_config(
        DataConfig, _dic_obj_fields["data"], _dic_sections["data"]
    )
    trainer_config: TrainerConfig = _create_config(
        TrainerConfig, _dic_obj_fields["trainer"], _dic_sections["trainer"]
    )
    _validate_model_config(model_config)
    _validate_data_config(data_config)
    _validate_trainer_config(trainer_config)

    return TrainingConfig(model=model_config, data=data_config, trainer=trainer_config)


def read_machine_config(str_file_path: str) -> MachineConfig:
    """Read local.toml, whose top level holds the MachineConfig fields.

    Every field is required and must be a non-empty path string.
    """
    _dic_values: dict[str, object] = _read_toml(str_file_path)
    machine_config: MachineConfig = _create_config(
        MachineConfig,
        signature(read_machine_config).parameters["str_file_path"],
        _dic_values,
    )
    for _field in fields(MachineConfig):
        _ensure_not_empty(machine_config, _field.name)
    return machine_config


def _read_toml(str_file_path: str) -> dict[str, object]:
    """Return the parsed TOML document."""
    with Path(str_file_path).open("rb") as _file:
        return tomllib.load(_file)


def _ensure_keys(
    dic_values: dict[str, object], dic_obj_fields: dict[str, Parameter]
) -> None:
    """Reject unknown keys first, then report the first missing key."""
    for _str_key in dic_values:
        if _str_key not in dic_obj_fields:
            raise ValueValidationNotAllowedError(
                tuple(dic_obj_fields.values()), _str_key, tuple(dic_obj_fields)
            )
    for _str_name, _obj_field in dic_obj_fields.items():
        if _str_name not in dic_values:
            raise ValueValidationRequiredError(_obj_field, None)


def _create_config[TConfig](
    typ_config: type[TConfig], obj_section_field: Parameter, obj_values: object
) -> TConfig:
    """Create a config dataclass from one TOML table, converting every value.

    obj_section_field identifies the table itself when it is not a table.
    """
    if not isinstance(obj_values, dict):
        raise TypeValidationError(
            obj_section_field, dict, type(obj_values), bol_is_none_allowed=False
        )
    _dic_obj_fields: dict[str, Parameter] = dict(signature(typ_config).parameters)
    _ensure_keys(obj_values, _dic_obj_fields)

    _dic_obj_field_types: dict[str, object] = {
        _field.name: _field.type for _field in fields(typ_config)
    }
    return typ_config(
        **{
            _str_name: _convert_value(
                _obj_field, _dic_obj_field_types[_str_name], obj_values[_str_name]
            )
            for _str_name, _obj_field in _dic_obj_fields.items()
        }
    )


def _convert_value(obj_field: Parameter, obj_type: object, obj_value: object) -> object:
    """Convert a TOML value to the declared field type or raise a validation error.

    Enum fields take their values, float fields also accept integers, tuple
    fields take arrays, and dict fields convert each value; bool never counts
    as a number.
    """
    if isinstance(obj_type, type) and issubclass(obj_type, Enum):
        _tpl_values: tuple[object, ...] = tuple(_enm.value for _enm in obj_type)
        if obj_value not in _tpl_values:
            raise ValueValidationNotAllowedError(obj_field, obj_value, _tpl_values)
        return obj_type(obj_value)

    _typ_origin: object = get_origin(obj_type)
    if _typ_origin is tuple:
        if not isinstance(obj_value, list):
            raise TypeValidationError(
                obj_field, list, type(obj_value), bol_is_none_allowed=False
            )
        return tuple(
            _convert_value(obj_field, get_args(obj_type)[0], _obj_item)
            for _obj_item in obj_value
        )
    if _typ_origin is dict:
        if not isinstance(obj_value, dict):
            raise TypeValidationError(
                obj_field, dict, type(obj_value), bol_is_none_allowed=False
            )
        return {
            _str_key: _convert_value(obj_field, get_args(obj_type)[1], _obj_item)
            for _str_key, _obj_item in obj_value.items()
        }

    if obj_type is object:
        return obj_value
    if (
        obj_type is float
        and isinstance(obj_value, int)
        and not isinstance(obj_value, bool)
    ):
        return float(obj_value)
    if (
        not isinstance(obj_type, type)
        or not isinstance(obj_value, obj_type)
        or (obj_type is not bool and isinstance(obj_value, bool))
    ):
        raise TypeValidationError(
            obj_field, obj_type, type(obj_value), bol_is_none_allowed=False
        )
    return obj_value


def _validate_model_config(model_config: ModelConfig) -> None:
    """Check model identity, quantization combination and LoRA ranges."""
    _ensure_not_empty(model_config, "base_model")
    _ensure_not_empty(model_config, "base_model_revision")
    if (
        model_config.double_quantization
        and model_config.quantization not in TPL_ENM_DOUBLE_QUANTIZATION_SUPPORTED
    ):
        raise ValueValidationNotAllowedError(
            _field_of(ModelConfig, "double_quantization"), True, (False,)
        )
    _ensure_range(model_config, "lora_r", 1, None, bol_is_maximum_inclusive=False)
    _ensure_range(model_config, "lora_alpha", 1, None, bol_is_maximum_inclusive=False)
    _ensure_range(
        model_config, "lora_dropout", 0.0, 1.0, bol_is_maximum_inclusive=False
    )
    if not model_config.lora_target_modules or not all(
        model_config.lora_target_modules
    ):
        raise ValueValidationRequiredError(
            _field_of(ModelConfig, "lora_target_modules"),
            model_config.lora_target_modules,
        )


def _validate_data_config(data_config: DataConfig) -> None:
    """Check split ratio, mix ratios and maximum length."""
    _ensure_range(
        data_config,
        "validation_ratio",
        0.0,
        1.0,
        bol_is_minimum_inclusive=False,
        bol_is_maximum_inclusive=False,
    )
    for _flt_ratio in data_config.mix_ratio.values():
        _ensure_number_in_range(
            _field_of(DataConfig, "mix_ratio"),
            _flt_ratio,
            0.0,
            1.0,
            bol_is_minimum_inclusive=True,
            bol_is_maximum_inclusive=True,
        )
    _ensure_range(data_config, "max_length", 1, None, bol_is_maximum_inclusive=False)


def _validate_trainer_config(trainer_config: TrainerConfig) -> None:
    """Check learning rate, warmup and every count is positive."""
    _ensure_range(
        trainer_config,
        "learning_rate",
        0.0,
        None,
        bol_is_minimum_inclusive=False,
        bol_is_maximum_inclusive=False,
    )
    _ensure_range(
        trainer_config, "warmup_ratio", 0.0, 1.0, bol_is_maximum_inclusive=False
    )
    for _str_name in (
        "num_epochs",
        "batch_size",
        "gradient_accumulation_steps",
        "eval_steps",
        "save_steps",
        "logging_steps",
        "save_total_limit",
    ):
        _ensure_range(
            trainer_config, _str_name, 1, None, bol_is_maximum_inclusive=False
        )


def _ensure_not_empty(obj_config: object, str_name: str) -> None:
    """Raise when a string field is empty or only whitespace."""
    _str_value: str = getattr(obj_config, str_name)
    if not _str_value.strip():
        raise ValueValidationRequiredError(
            _field_of(type(obj_config), str_name), _str_value
        )


def _ensure_range(
    obj_config: object,
    str_name: str,
    flt_minimum: float | None,
    flt_maximum: float | None,
    *,
    bol_is_minimum_inclusive: bool = True,
    bol_is_maximum_inclusive: bool = True,
) -> None:
    """Raise when a numeric field is not finite or falls outside its range."""
    _ensure_number_in_range(
        _field_of(type(obj_config), str_name),
        getattr(obj_config, str_name),
        flt_minimum,
        flt_maximum,
        bol_is_minimum_inclusive=bol_is_minimum_inclusive,
        bol_is_maximum_inclusive=bol_is_maximum_inclusive,
    )


def _ensure_number_in_range(
    obj_field: Parameter,
    flt_value: float,
    flt_minimum: float | None,
    flt_maximum: float | None,
    *,
    bol_is_minimum_inclusive: bool,
    bol_is_maximum_inclusive: bool,
) -> None:
    """Raise ValueValidationRangeError for a non-finite or out of range number."""
    _bol_is_below: bool = flt_minimum is not None and (
        flt_value < flt_minimum
        or (not bol_is_minimum_inclusive and flt_value == flt_minimum)
    )
    _bol_is_above: bool = flt_maximum is not None and (
        flt_value > flt_maximum
        or (not bol_is_maximum_inclusive and flt_value == flt_maximum)
    )
    if not math.isfinite(flt_value) or _bol_is_below or _bol_is_above:
        raise ValueValidationRangeError(
            obj_field,
            flt_value,
            flt_minimum,
            flt_maximum,
            bol_is_minimum_inclusive,
            bol_is_maximum_inclusive,
            True,
        )


def _field_of(typ_config: type[object], str_name: str) -> Parameter:
    """Return the constructor parameter that identifies a config field."""
    return signature(typ_config).parameters[str_name]
