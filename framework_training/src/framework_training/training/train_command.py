"""Shared train command: prepare a run, then train once the training modules exist."""

import argparse
import logging
from inspect import signature
from pathlib import Path

from framework_common.errors.standalones.validation.value_validation_error import (
    ValueValidationNotAllowedError,
)
from framework_training.shared.config.function_config import (
    read_machine_config,
    read_training_config,
)
from framework_training.shared.config.machine_config import MachineConfig
from framework_training.shared.config.training_config import TrainingConfig
from framework_training.shared.dataset.dataset_manifest import DatasetManifest
from framework_training.shared.dataset.function_dataset import (
    read_dataset,
    read_dataset_manifest,
)
from framework_training.shared.dataset.record.dataset_record_base import (
    DatasetRecordBase,
)
from framework_training.shared.model.function_base_model import (
    verify_base_model_revision,
    verify_chat_template_options,
    verify_lora_target_modules,
)
from framework_training.shared.run.run_directory import RunDirectory
from framework_training.training.prepared_dataset import (
    DIC_TYP_RECORD_BY_DATA_TYPE,
    PreparedDataset,
)

_logger: logging.Logger = logging.getLogger(__name__)


def run_train_command(
    str_project: str, lst_str_arguments: list[str] | None = None
) -> int:
    """Run the train command and return a process exit code.

    The consuming project supplies str_project, the project part of the run
    ID, such as ileague. Every input is read, checked and split before the
    run directory is created, so a failed check leaves no run behind. The run
    then receives train/config.toml, train.jsonl, validation.jsonl and
    split.json. A failure after the run exists keeps it and logs its path.
    Training itself is not implemented yet, so a prepared run still returns
    1. It must not import the actual-training extra at module level.
    lst_str_arguments defaults to the process arguments.
    """
    _arguments: argparse.Namespace = _create_parser().parse_args(lst_str_arguments)
    _run_directory: RunDirectory | None = None
    try:
        RunDirectory.validate_scope(_arguments.dataset)
        _training_config: TrainingConfig = read_training_config(_arguments.config)
        _machine_config: MachineConfig = read_machine_config(_arguments.machine)
        _str_base_model_directory: str = _machine_config.get_base_model_directory(
            _training_config.model.base_model
        )
        if not Path(_str_base_model_directory).is_dir():
            raise FileNotFoundError(
                f"Base model directory {_str_base_model_directory} does not exist."
            )
        verify_base_model_revision(
            _str_base_model_directory, _training_config.model.base_model_revision
        )
        verify_chat_template_options(
            _str_base_model_directory, _training_config.data.chat_template_options
        )
        verify_lora_target_modules(
            _str_base_model_directory, _training_config.model.lora_target_modules
        )

        _prepared_dataset: PreparedDataset = _prepare_dataset(
            _training_config,
            str(Path(_machine_config.datasets_directory, _arguments.dataset)),
        )
        _run_directory = RunDirectory.create(
            _machine_config.runs_directory,
            _training_config.model.base_model,
            str_project,
            _arguments.dataset,
            _training_config.compute_hash(),
            _prepared_dataset.dataset_manifest.data_revision,
        )
        Path(_run_directory.train_directory).mkdir(exist_ok=False)
        with Path(_run_directory.config_file_path).open("xb") as _file:
            _file.write(Path(_arguments.config).read_bytes())
        _prepared_dataset.write(_run_directory)
    except Exception:
        if _run_directory is None:
            _logger.exception("Train failed before the run directory was created.")
        else:
            _logger.exception(
                "Train failed; the run directory %s is kept.", _run_directory.directory
            )
        return 1

    print(f"run_id: {_run_directory.run_id}")
    print(f"split_revision: {_prepared_dataset.split_manifest.split_revision}")
    print(f"train_kind_counts: {_prepared_dataset.split_manifest.train_kind_counts}")
    print(
        "validation_kind_counts: "
        f"{_prepared_dataset.split_manifest.validation_kind_counts}"
    )
    _logger.error(
        "Training is not implemented yet; the run %s is prepared only.",
        _run_directory.directory,
    )
    return 1


def _prepare_dataset(
    training_config: TrainingConfig, str_dataset_directory: str
) -> PreparedDataset:
    """Read the dataset with the record class of its data type and split it."""
    _dataset_manifest: DatasetManifest = read_dataset_manifest(str_dataset_directory)
    if _dataset_manifest.data_type not in DIC_TYP_RECORD_BY_DATA_TYPE:
        raise ValueValidationNotAllowedError(
            obj_field=signature(_prepare_dataset).parameters["str_dataset_directory"],
            obj_actual=_dataset_manifest.data_type,
            tpl_allowed_values=tuple(DIC_TYP_RECORD_BY_DATA_TYPE),
        )
    _lst_records: list[DatasetRecordBase]
    _dataset_manifest, _lst_records = read_dataset(
        str_dataset_directory, DIC_TYP_RECORD_BY_DATA_TYPE[_dataset_manifest.data_type]
    )
    return PreparedDataset.from_dataset(
        _dataset_manifest,
        _lst_records,
        training_config.data.split_seed,
        training_config.data.validation_ratio,
        training_config.data.mix_ratio,
    )


def _create_parser() -> argparse.ArgumentParser:
    """Return the argument parser for the train command."""
    _parser: argparse.ArgumentParser = argparse.ArgumentParser(
        prog="train",
        description="Train a LoRA adapter from a dataset and a TOML configuration.",
    )
    _parser.add_argument(
        "--config", required=True, help="Training configuration TOML file."
    )
    _parser.add_argument(
        "--machine", required=True, help="Machine paths TOML file (local.toml)."
    )
    _parser.add_argument(
        "--dataset",
        required=True,
        help="Dataset directory name under datasets_directory; also the run scope.",
    )
    return _parser
