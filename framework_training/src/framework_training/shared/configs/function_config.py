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
    RangeNumber,
    ValueValidationNotAllowedError,
    ValueValidationRangeError,
    ValueValidationRequiredError,
)
from framework_training.shared.configs.cfg_data import CfgData
from framework_training.shared.configs.cfg_machine import CfgMachine
from framework_training.shared.configs.cfg_model import CfgModel
from framework_training.shared.configs.cfg_trainer import CfgTrainer
from framework_training.shared.configs.cfg_training import CfgTraining

TPL_ENM_DOUBLE_QUANTIZATION_SUPPORTED: tuple[EnumTrainingQuantization, ...] = (
    EnumTrainingQuantization.NF4,
    EnumTrainingQuantization.FP4,
)


def read_training_config(str_file_path: str) -> CfgTraining:
    """Read training.toml with [model], [data] and [trainer] sections.

    Every field is required and unknown keys are rejected, so the file always
    shows the complete experiment. Raises the framework_common validation
    errors when a section or value is missing, mistyped or out of range.
    """
    _dic_sections: dict[str, object] = _read_toml(str_file_path)
    _dic_obj_fields: dict[str, Parameter] = dict(signature(CfgTraining).parameters)
    _ensure_keys(_dic_sections, _dic_obj_fields)

    _cfg_model: CfgModel = _create_config(
        CfgModel, _dic_obj_fields["model"], _dic_sections["model"]
    )
    _cfg_data: CfgData = _create_config(
        CfgData, _dic_obj_fields["data"], _dic_sections["data"]
    )
    _cfg_trainer: CfgTrainer = _create_config(
        CfgTrainer, _dic_obj_fields["trainer"], _dic_sections["trainer"]
    )
    _validate_model_config(_cfg_model)
    _validate_data_config(_cfg_data)
    _validate_trainer_config(_cfg_trainer)

    return CfgTraining(model=_cfg_model, data=_cfg_data, trainer=_cfg_trainer)


def read_machine_config(str_file_path: str) -> CfgMachine:
    """Read local.toml, whose top level holds the CfgMachine fields.

    Every field is required and must be a non-empty path string.
    """
    _dic_values: dict[str, object] = _read_toml(str_file_path)
    _cfg_machine: CfgMachine = _create_config(
        CfgMachine,
        signature(read_machine_config).parameters["str_file_path"],
        _dic_values,
    )
    for _field_config in fields(CfgMachine):
        _ensure_not_empty(_cfg_machine, _field_config.name)
    return _cfg_machine


def _read_toml(str_file_path: str) -> dict[str, object]:
    """Return the parsed TOML document."""
    with Path(str_file_path).open("rb") as _file_config:
        return tomllib.load(_file_config)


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
        _field_config.name: _field_config.type for _field_config in fields(typ_config)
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
        _tpl_values: tuple[object, ...] = tuple(
            _enm_member.value for _enm_member in obj_type
        )
        if obj_value not in _tpl_values:
            raise ValueValidationNotAllowedError(obj_field, obj_value, _tpl_values)
        return obj_type(obj_value)

    _obj_origin: object = get_origin(obj_type)
    if _obj_origin is tuple:
        if not isinstance(obj_value, list):
            raise TypeValidationError(
                obj_field, list, type(obj_value), bol_is_none_allowed=False
            )
        return tuple(
            _convert_value(obj_field, get_args(obj_type)[0], _obj_item)
            for _obj_item in obj_value
        )
    if _obj_origin is dict:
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


def _validate_model_config(cfg_model: CfgModel) -> None:
    """Check model identity, quantization combination and LoRA ranges."""
    _ensure_not_empty(cfg_model, "base_model")
    _ensure_not_empty(cfg_model, "base_model_revision")
    if (
        cfg_model.double_quantization
        and cfg_model.quantization not in TPL_ENM_DOUBLE_QUANTIZATION_SUPPORTED
    ):
        raise ValueValidationNotAllowedError(
            _field_of(CfgModel, "double_quantization"), True, (False,)
        )
    _ensure_range(cfg_model, "lora_r", 1, None, bol_is_maximum_inclusive=False)
    _ensure_range(cfg_model, "lora_alpha", 1, None, bol_is_maximum_inclusive=False)
    _ensure_range(cfg_model, "lora_dropout", 0.0, 1.0, bol_is_maximum_inclusive=False)
    if not cfg_model.lora_target_modules or not all(cfg_model.lora_target_modules):
        raise ValueValidationRequiredError(
            _field_of(CfgModel, "lora_target_modules"),
            cfg_model.lora_target_modules,
        )


def _validate_data_config(cfg_data: CfgData) -> None:
    """Check split ratio, mix ratios and maximum length."""
    _ensure_range(
        cfg_data,
        "validation_ratio",
        0.0,
        1.0,
        bol_is_minimum_inclusive=False,
        bol_is_maximum_inclusive=False,
    )
    for _flt_ratio in cfg_data.mix_ratio.values():
        _ensure_number_in_range(
            _field_of(CfgData, "mix_ratio"),
            _flt_ratio,
            0.0,
            1.0,
            bol_is_minimum_inclusive=True,
            bol_is_maximum_inclusive=True,
        )
    _ensure_range(cfg_data, "max_length", 1, None, bol_is_maximum_inclusive=False)


def _validate_trainer_config(cfg_trainer: CfgTrainer) -> None:
    """Check learning rate, warmup and every count is positive."""
    _ensure_range(
        cfg_trainer,
        "learning_rate",
        0.0,
        None,
        bol_is_minimum_inclusive=False,
        bol_is_maximum_inclusive=False,
    )
    _ensure_range(cfg_trainer, "warmup_ratio", 0.0, 1.0, bol_is_maximum_inclusive=False)
    for _str_name in (
        "num_epochs",
        "batch_size",
        "gradient_accumulation_steps",
        "eval_steps",
        "save_steps",
        "logging_steps",
        "save_total_limit",
    ):
        _ensure_range(cfg_trainer, _str_name, 1, None, bol_is_maximum_inclusive=False)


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
    num_minimum: RangeNumber | None,
    num_maximum: RangeNumber | None,
    *,
    bol_is_minimum_inclusive: bool = True,
    bol_is_maximum_inclusive: bool = True,
) -> None:
    """Raise when a numeric field is not finite or falls outside its range."""
    _ensure_number_in_range(
        _field_of(type(obj_config), str_name),
        getattr(obj_config, str_name),
        num_minimum,
        num_maximum,
        bol_is_minimum_inclusive=bol_is_minimum_inclusive,
        bol_is_maximum_inclusive=bol_is_maximum_inclusive,
    )


def _ensure_number_in_range(
    obj_field: Parameter,
    num_value: RangeNumber,
    num_minimum: RangeNumber | None,
    num_maximum: RangeNumber | None,
    *,
    bol_is_minimum_inclusive: bool,
    bol_is_maximum_inclusive: bool,
) -> None:
    """Raise ValueValidationRangeError for a non-finite or out of range number."""
    _bol_is_below: bool = num_minimum is not None and (
        num_value < num_minimum
        or (not bol_is_minimum_inclusive and num_value == num_minimum)
    )
    _bol_is_above: bool = num_maximum is not None and (
        num_value > num_maximum
        or (not bol_is_maximum_inclusive and num_value == num_maximum)
    )
    if not math.isfinite(num_value) or _bol_is_below or _bol_is_above:
        raise ValueValidationRangeError(
            obj_field,
            num_value,
            num_minimum,
            num_maximum,
            bol_is_minimum_inclusive,
            bol_is_maximum_inclusive,
            True,
        )


def _field_of(typ_config: type[object], str_name: str) -> Parameter:
    """Return the constructor parameter that identifies a config field."""
    return signature(typ_config).parameters[str_name]
