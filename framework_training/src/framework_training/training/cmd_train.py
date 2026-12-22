"""Shared train command: prepare a run, then train once the training modules exist."""

import argparse
import logging
from inspect import signature
from pathlib import Path

from framework_common.errors.standalones.validation.value_validation_error import (
    ValueValidationNotAllowedError,
)
from framework_training.shared.configs.cfg_machine import CfgMachine
from framework_training.shared.configs.cfg_training import CfgTraining
from framework_training.shared.configs.function_config import (
    read_machine_config,
    read_training_config,
)
from framework_training.shared.datasets.function_dataset import (
    read_dataset,
    read_dataset_manifest,
)
from framework_training.shared.datasets.mfst_dataset import MfstDataset
from framework_training.shared.datasets.samples.sample_base import (
    SampleBase,
)
from framework_training.shared.models.function_base_model import (
    verify_base_model_revision,
    verify_chat_template_options,
    verify_lora_target_modules,
)
from framework_training.shared.runs.dir_run import DirRun
from framework_training.training.dataset_prepared import (
    DIC_TYP_SAMPLE_BY_DATA_TYPE,
    DatasetPrepared,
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
    _namespace_arguments: argparse.Namespace = _create_parser().parse_args(
        lst_str_arguments
    )
    _dir_run: DirRun | None = None
    try:
        DirRun.validate_scope(_namespace_arguments.dataset)
        _cfg_training: CfgTraining = read_training_config(_namespace_arguments.config)
        _cfg_machine: CfgMachine = read_machine_config(_namespace_arguments.machine)
        _str_base_model_directory: str = _cfg_machine.get_base_model_directory(
            _cfg_training.model.base_model
        )
        if not Path(_str_base_model_directory).is_dir():
            raise FileNotFoundError(
                f"Base model directory {_str_base_model_directory} does not exist."
            )
        verify_base_model_revision(
            _str_base_model_directory, _cfg_training.model.base_model_revision
        )
        verify_chat_template_options(
            _str_base_model_directory, _cfg_training.data.chat_template_options
        )
        verify_lora_target_modules(
            _str_base_model_directory, _cfg_training.model.lora_target_modules
        )

        _dataset_prepared: DatasetPrepared = _prepare_dataset(
            _cfg_training,
            str(Path(_cfg_machine.datasets_directory, _namespace_arguments.dataset)),
        )
        _dir_run = DirRun.create(
            _cfg_machine.runs_directory,
            _cfg_training.model.base_model,
            str_project,
            _namespace_arguments.dataset,
            _cfg_training.compute_hash(),
            _dataset_prepared.manifest_dataset.data_revision,
        )
        Path(_dir_run.train_directory).mkdir(exist_ok=False)
        with Path(_dir_run.config_file_path).open("xb") as _file_config:
            _file_config.write(Path(_namespace_arguments.config).read_bytes())
        _dataset_prepared.write(_dir_run)
    except Exception:
        if _dir_run is None:
            _logger.exception("Train failed before the run directory was created.")
        else:
            _logger.exception(
                "Train failed; the run directory %s is kept.", _dir_run.directory
            )
        return 1

    print(f"run_id: {_dir_run.run_id}")
    print(f"split_revision: {_dataset_prepared.manifest_split.split_revision}")
    print(f"train_kind_counts: {_dataset_prepared.manifest_split.train_kind_counts}")
    print(
        "validation_kind_counts: "
        f"{_dataset_prepared.manifest_split.validation_kind_counts}"
    )
    _logger.error(
        "Training is not implemented yet; the run %s is prepared only.",
        _dir_run.directory,
    )
    return 1


def _prepare_dataset(
    cfg_training: CfgTraining, str_dataset_directory: str
) -> DatasetPrepared:
    """Read the dataset with the sample class of its data type and split it."""
    _mfst_dataset: MfstDataset = read_dataset_manifest(str_dataset_directory)
    if _mfst_dataset.data_type not in DIC_TYP_SAMPLE_BY_DATA_TYPE:
        raise ValueValidationNotAllowedError(
            obj_field=signature(_prepare_dataset).parameters["str_dataset_directory"],
            obj_actual=_mfst_dataset.data_type,
            tpl_allowed_values=tuple(DIC_TYP_SAMPLE_BY_DATA_TYPE),
        )
    _lst_smpl_source: list[SampleBase]
    _mfst_dataset, _lst_smpl_source = read_dataset(
        str_dataset_directory, DIC_TYP_SAMPLE_BY_DATA_TYPE[_mfst_dataset.data_type]
    )
    return DatasetPrepared.from_dataset(
        _mfst_dataset,
        _lst_smpl_source,
        cfg_training.data.split_seed,
        cfg_training.data.validation_ratio,
        cfg_training.data.mix_ratio,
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
