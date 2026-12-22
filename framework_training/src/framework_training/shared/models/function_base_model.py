"""Checks on a local base model copy that need no actual-training packages."""

import json
import re
from inspect import signature
from pathlib import Path

from framework_common.enums.training.enum_training_lora_target_module import (
    EnumTrainingLoraTargetModule,
)
from framework_common.enums.training.enum_training_model_architecture import (
    EnumTrainingModelArchitecture,
)
from framework_common.errors.standalones.training.base_model_revision_mismatch_error import (
    BaseModelRevisionMismatchError,
)
from framework_common.errors.standalones.validation.value_validation_error import (
    ValueValidationError,
    ValueValidationNotAllowedError,
)
from framework_training.shared.configs.cfg_data import CfgData
from framework_training.shared.configs.cfg_model import CfgModel

STR_DOWNLOAD_METADATA_DIRECTORY: str = ".cache/huggingface/download"
STR_DOWNLOAD_METADATA_PATTERN: str = "*.metadata"
STR_CHAT_TEMPLATE_FILE_NAME: str = "chat_template.jinja"
STR_CHAT_TEMPLATE_OPTION_EXPECTED: str = "a variable used by chat_template.jinja"
STR_MODEL_CONFIG_FILE_NAME: str = "config.json"
STR_MODEL_TYPE_KEY: str = "model_type"


def verify_base_model_revision(str_directory: str, str_expected_revision: str) -> None:
    """Raise unless every downloaded file of the base model is the expected revision.

    `hf download --revision <commit> --local-dir <directory>` writes one
    .metadata file per downloaded file under STR_DOWNLOAD_METADATA_DIRECTORY,
    and its first line is the commit the file came from. A copy without these
    files has no recorded revision, so FileNotFoundError is raised instead of
    trusting it. Different or unexpected commits raise
    BaseModelRevisionMismatchError with every commit found.
    """
    _path_metadata_directory: Path = Path(
        str_directory, STR_DOWNLOAD_METADATA_DIRECTORY
    )
    _lst_path_metadata: list[Path] = sorted(
        _path_metadata_directory.rglob(STR_DOWNLOAD_METADATA_PATTERN)
    )
    if not _lst_path_metadata:
        raise FileNotFoundError(
            f"Base model directory {str_directory} has no download metadata; "
            f"download it again with `hf download <base_model> --revision "
            f"{str_expected_revision} --local-dir {str_directory}`."
        )

    _set_str_revisions: set[str] = {
        _read_first_line(_path_metadata) for _path_metadata in _lst_path_metadata
    }
    if _set_str_revisions != {str_expected_revision}:
        raise BaseModelRevisionMismatchError(
            str_expected_revision, tuple(sorted(_set_str_revisions))
        )


def verify_chat_template_options(
    str_directory: str, dic_options: dict[str, object]
) -> None:
    """Raise unless every option name appears in the base model's chat template.

    apply_chat_template silently ignores variables its template never reads,
    so a misspelled name or one left over from another model would change
    nothing. Each name must appear as a whole word in
    STR_CHAT_TEMPLATE_FILE_NAME; the first one that does not raises
    ValueValidationError. Empty options need no template.
    """
    if not dic_options:
        return
    _str_template: str = Path(str_directory, STR_CHAT_TEMPLATE_FILE_NAME).read_text(
        encoding="utf-8"
    )
    for _str_name in dic_options:
        if re.search(rf"\b{re.escape(_str_name)}\b", _str_template) is None:
            raise ValueValidationError(
                signature(CfgData).parameters["chat_template_options"],
                STR_CHAT_TEMPLATE_OPTION_EXPECTED,
                _str_name,
            )


def verify_lora_target_modules(
    str_directory: str, tpl_enm_modules: tuple[EnumTrainingLoraTargetModule, ...]
) -> None:
    """Raise unless every LoRA target module belongs to the base model architecture.

    The architecture is the top-level STR_MODEL_TYPE_KEY of
    STR_MODEL_CONFIG_FILE_NAME, so no weights are loaded. An architecture
    missing from EnumTrainingModelArchitecture, or a module whose
    architectures do not include it, raises ValueValidationNotAllowedError
    with the allowed values.
    """
    with Path(str_directory, STR_MODEL_CONFIG_FILE_NAME).open(
        encoding="utf-8"
    ) as _file_model_config:
        _obj_model_type: object = json.load(_file_model_config).get(STR_MODEL_TYPE_KEY)
    _tpl_str_architectures: tuple[str, ...] = tuple(
        _enm_supported.value for _enm_supported in EnumTrainingModelArchitecture
    )
    if _obj_model_type not in _tpl_str_architectures:
        raise ValueValidationNotAllowedError(
            signature(CfgModel).parameters["base_model"],
            _obj_model_type,
            _tpl_str_architectures,
        )

    _enm_architecture: EnumTrainingModelArchitecture = EnumTrainingModelArchitecture(
        _obj_model_type
    )
    for _enm_module in tpl_enm_modules:
        if _enm_architecture not in _enm_module.architectures:
            raise ValueValidationNotAllowedError(
                signature(CfgModel).parameters["lora_target_modules"],
                _enm_module.value,
                tuple(
                    _enm_target.value
                    for _enm_target in EnumTrainingLoraTargetModule
                    if _enm_architecture in _enm_target.architectures
                ),
            )


def _read_first_line(path_file: Path) -> str:
    """Return the first line of a UTF-8 text file without surrounding whitespace."""
    with path_file.open(encoding="utf-8") as _file_metadata:
        return _file_metadata.readline().strip()
